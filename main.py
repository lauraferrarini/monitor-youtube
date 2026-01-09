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

    # Memória Global (para não repetir vídeo que já apareceu em outro país)
    ids_globais_vistos = set()

    for region in REGIONS:
        print(f"=== VENDO REGIÃO: {region} ===")
        lista_do_pais = []

        def processar_itens(items):
            for item in items:
                video_id = item['id']
                
                # 1. Checa memória global
                if video_id in ids_globais_vistos: 
                    continue
                
                snippet = item['snippet']
                content = item['contentDetails']
                stats = item['statistics'] # Pegamos as estatísticas
                
                # 2. Filtro de Views (NOVO)
                # Regra: Se NÃO for Brasil E tiver menos de 10k views -> Pula
                views = int(stats.get('viewCount', 0))
                if region != 'BR' and views < 10000:
                    continue

                # 3. Filtro de Categoria (Só música)
                if snippet.get('categoryId') != '10': continue
                
                # 4. Filtro de Data (5 dias)
                try:
                    publicado_em = datetime.fromisoformat(snippet['publishedAt'].replace('Z', '+00:00'))
                    if publicado_em < data_limite: continue
                except: continue
                    
                # 5. Filtro de Duração (< 20 min)
                duracao = isodate.parse_duration(content['duration'])
                if duracao.total_seconds() > (20 * 60): continue
                
                # Formatação
                titulo = snippet['title'].replace(';', '')
                link = f"https://www.youtube.com/watch?v={video_id}"
                
                # Adiciona na memória e na lista
                ids_globais_vistos.add(video_id)
                lista_do_pais.append(f"{titulo}; {link}")

        try:
            # Note que adicionei "statistics" no parâmetro 'part'
            req_geral = youtube.videos().list(
                part="snippet,contentDetails,statistics", 
                chart="mostPopular", 
                regionCode=region, 
                maxResults=50
            ).execute()
            processar_itens(req_geral.get('items', []))
            
            req_musica = youtube.videos().list(
                part="snippet,contentDetails,statistics", 
                chart="mostPopular", 
                regionCode=region, 
                videoCategoryId='10', 
                maxResults=30
            ).execute()
            processar_itens(req_musica.get('items', []))
            
            if lista_do_pais:
                for linha in lista_do_pais:
                    print(linha)
            else:
                print("  (Sem novidades ou vídeos abaixo de 10k views)")

        except Exception as e:
            print(f"Erro na região {region}: {e}")

if __name__ == "__main__":
    get_filtered_videos()
