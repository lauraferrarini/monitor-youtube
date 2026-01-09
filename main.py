import os
import isodate
from googleapiclient.discovery import build
from datetime import datetime, timedelta, timezone

# 1. Configuração
API_KEY = os.environ.get('YOUTUBE_API_KEY')
REGIONS = ['US', 'FR', 'NL', 'DE', 'IT', 'PT', 'BR']

def get_filtered_videos():
    if not API_KEY:
        print("ERRO: API Key não encontrada.")
        return

    youtube = build('youtube', 'v3', developerKey=API_KEY)
    data_limite = datetime.now(timezone.utc) - timedelta(days=5)

    print(f"--- RELATORIO UNIFICADO: {datetime.now().strftime('%d/%m/%Y')} ---\n")

    # MUDANÇA: A memória agora é global, fora do loop dos países
    ids_globais_vistos = set()

    for region in REGIONS:
        print(f"=== VENDO REGIÃO: {region} ===")
        lista_do_pais = []

        def processar_itens(items):
            for item in items:
                video_id = item['id']
                
                # Checa na memória global se esse vídeo já apareceu em OUTRO país
                if video_id in ids_globais_vistos: 
                    continue
                
                snippet = item['snippet']
                content = item['contentDetails']
                
                # Filtros normais
                if snippet.get('categoryId') != '10': continue
                
                try:
                    publicado_em = datetime.fromisoformat(snippet['publishedAt'].replace('Z', '+00:00'))
                    if publicado_em < data_limite: continue
                except: continue
                    
                duracao = isodate.parse_duration(content['duration'])
                if duracao.total_seconds() > (20 * 60): continue
                
                # Formatação
                titulo = snippet['title'].replace(';', '')
                link = f"https://www.youtube.com/watch?v={video_id}"
                
                # Adiciona na memória global
                ids_globais_vistos.add(video_id)
                lista_do_pais.append(f"{titulo}; {link}")

        try:
            # Puxa dados
            req_geral = youtube.videos().list(
                part="snippet,contentDetails", chart="mostPopular", regionCode=region, maxResults=50
            ).execute()
            processar_itens(req_geral.get('items', []))
            
            req_musica = youtube.videos().list(
                part="snippet,contentDetails", chart="mostPopular", regionCode=region, videoCategoryId='10', maxResults=30
            ).execute()
            processar_itens(req_musica.get('items', []))
            
            # Imprime só se tiver novidade nesse país
            if lista_do_pais:
                for linha in lista_do_pais:
                    print(linha)
            else:
                print("  (Todos os hits daqui já apareceram em países anteriores)")

        except Exception as e:
            print(f"Erro na região {region}: {e}")

if __name__ == "__main__":
    get_filtered_videos()
