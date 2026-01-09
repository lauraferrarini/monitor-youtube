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

    print(f"--- RELATORIO: {datetime.now().strftime('%d/%m/%Y')} ---\n")

    for region in REGIONS:
        print(f"=== {region} ===")
        lista_final = []
        ids_vistos = set()

        def processar_itens(items):
            for item in items:
                video_id = item['id']
                if video_id in ids_vistos: continue
                
                snippet = item['snippet']
                content = item['contentDetails']
                
                # Filtros
                if snippet.get('categoryId') != '10': continue # Só música
                
                try:
                    publicado_em = datetime.fromisoformat(snippet['publishedAt'].replace('Z', '+00:00'))
                    if publicado_em < data_limite: continue # Só recentes (5 dias)
                except: continue
                    
                duracao = isodate.parse_duration(content['duration'])
                if duracao.total_seconds() > (20 * 60): continue # Só < 20min
                
                # --- FORMATAÇÃO NOVA ---
                titulo = snippet['title'].replace(';', '') # Remove ; do titulo pra não quebrar formato
                link = f"https://www.youtube.com/watch?v={video_id}"
                
                ids_vistos.add(video_id)
                
                # AQUI MUDOU: Título; Link
                lista_final.append(f"{titulo}; {link}")

        try:
            # Top 50 Geral
            req_geral = youtube.videos().list(
                part="snippet,contentDetails", chart="mostPopular", regionCode=region, maxResults=50
            ).execute()
            processar_itens(req_geral.get('items', []))
            
            # Top 30 Música
            req_musica = youtube.videos().list(
                part="snippet,contentDetails", chart="mostPopular", regionCode=region, videoCategoryId='10', maxResults=30
            ).execute()
            processar_itens(req_musica.get('items', []))
            
            # Imprime
            if not lista_final:
                print("Nenhum encontrado.")
            else:
                for linha in lista_final:
                    print(linha)
            print("") # Linha em branco entre países

        except Exception as e:
            print(f"Erro na região {region}: {e}")

if __name__ == "__main__":
    get_filtered_videos()
