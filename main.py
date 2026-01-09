import os
import isodate
from googleapiclient.discovery import build
from datetime import datetime, timedelta, timezone

# 1. Configuração
API_KEY = os.environ.get('YOUTUBE_API_KEY')
REGIONS = ['US', 'FR', 'NL', 'DE', 'IT', 'PT', 'BR'] # Seus países alvo

def get_filtered_videos():
    if not API_KEY:
        print("ERRO CRÍTICO: API Key não encontrada nos segredos.")
        return

    youtube = build('youtube', 'v3', developerKey=API_KEY)
    
    # Data limite: Agora (UTC) - 5 dias
    data_limite = datetime.now(timezone.utc) - timedelta(days=5)

    print(f"--- INICIANDO VARREDURA: {datetime.now().strftime('%d/%m/%Y')} ---\n")

    # Loop para rodar país por país
    for region in REGIONS:
        print(f"================== {region} ==================")
        lista_final = []
        ids_vistos = set() # Reseta o filtro de duplicatas para cada país

        # Função interna de processamento
        def processar_itens(items):
            for item in items:
                video_id = item['id']
                
                # Regra: Duplicata
                if video_id in ids_vistos: continue
                
                snippet = item['snippet']
                content = item['contentDetails']
                
                # Regra: Só Música (Cat 10)
                if snippet.get('categoryId') != '10': continue
                    
                # Regra: Data (Últimos 5 dias)
                try:
                    publicado_em = datetime.fromisoformat(snippet['publishedAt'].replace('Z', '+00:00'))
                    if publicado_em < data_limite: continue 
                except: continue # Se der erro na data, ignora
                    
                # Regra: Duração (< 20 min)
                duracao = isodate.parse_duration(content['duration'])
                if duracao.total_seconds() > (20 * 60): continue
                
                # Formatação Limpa
                desc = snippet.get('description', '').replace('\n', ' ').replace('\r', '')[:100] + "..."
                titulo = snippet['title']
                link = f"https://www.youtube.com/watch?v={video_id}"
                
                ids_vistos.add(video_id)
                lista_final.append(f"{titulo} || [{link}] || {desc}")

        try:
            # Puxa 50 Gerais
            req_geral = youtube.videos().list(
                part="snippet,contentDetails", chart="mostPopular", regionCode=region, maxResults=50
            ).execute()
            processar_itens(req_geral.get('items', []))
            
            # Puxa 30 Música
            req_musica = youtube.videos().list(
                part="snippet,contentDetails", chart="mostPopular", regionCode=region, videoCategoryId='10', maxResults=30
            ).execute()
            processar_itens(req_musica.get('items', []))
            
            # Imprime resultado do país
            if not lista_final:
                print("  > Nenhum vídeo encontrado com os filtros atuais.")
            else:
                for linha in lista_final:
                    print(linha)
            print("\n")

        except Exception as e:
            print(f"  > Erro ao processar região {region}: {e}")

if __name__ == "__main__":
    get_filtered_videos()