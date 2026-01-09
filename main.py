import os
import json
import isodate
from googleapiclient.discovery import build
from datetime import datetime, timedelta, timezone

# 1. Configuração
API_KEY = os.environ.get('YOUTUBE_API_KEY')
REGIONS = ['US', 'FR', 'NL', 'DE', 'IT', 'PT', 'BR']
ARQUIVO_HISTORICO = 'history.json'

def carregar_historico():
    if os.path.exists(ARQUIVO_HISTORICO):
        with open(ARQUIVO_HISTORICO, 'r') as f:
            return json.load(f)
    return {}

def salvar_historico_limpo(historico_dict):
    # Data de corte: Hoje - 30 dias
    data_corte = (datetime.now() - timedelta(days=30)).strftime('%Y-%m-%d')
    
    # Extermina registros velhos (mantém só os que são 'maiores' que a data de corte)
    novo_historico = {
        vid: data for vid, data in historico_dict.items() 
        if data > data_corte
    }
    
    with open(ARQUIVO_HISTORICO, 'w') as f:
        json.dump(novo_historico, f, indent=2)

def get_filtered_videos():
    if not API_KEY:
        print("ERRO: API Key não encontrada.")
        return

    youtube = build('youtube', 'v3', developerKey=API_KEY)
    
    # Data limite para o vídeo ser considerado "recente" (postado há 5 dias)
    data_limite_postagem = datetime.now(timezone.utc) - timedelta(days=5)
    hoje_str = datetime.now().strftime('%Y-%m-%d')

    # Carrega a memória de longo prazo
    historico = carregar_historico()
    
    # Memória da sessão atual (para não repetir entre países no mesmo dia)
    ids_sessao_atual = set()

    print(f"--- RELATORIO UNIFICADO: {datetime.now().strftime('%d/%m/%Y')} ---\n")

    tem_novidade = False

    for region in REGIONS:
        print(f"=== VENDO REGIÃO: {region} ===")
        lista_do_pais = []

        def processar_itens(items):
            nonlocal tem_novidade
            for item in items:
                video_id = item['id']
                
                # 1. Checa memória da sessão (duplicata de país hoje)
                if video_id in ids_sessao_atual: continue

                # 2. Checa memória de LONGO PRAZO (já vi semana passada?)
                if video_id in historico: continue
                
                snippet = item['snippet']
                content = item['contentDetails']
                stats = item['statistics']
                
                # Filtros
                views = int(stats.get('viewCount', 0))
                if region != 'BR' and views < 10000: continue # Filtro 10k views
                
                if snippet.get('categoryId') != '10': continue # Só música
                
                try:
                    publicado_em = datetime.fromisoformat(snippet['publishedAt'].replace('Z', '+00:00'))
                    if publicado_em < data_limite_postagem: continue
                except: continue
                    
                duracao = isodate.parse_duration(content['duration'])
                if duracao.total_seconds() > (20 * 60): continue
                
                # --- Se passou em tudo ---
                titulo = snippet['title'].replace(';', '')
                link = f"https://www.youtube.com/watch?v={video_id}"
                
                # Adiciona nas memórias
                ids_sessao_atual.add(video_id)      # Memória do dia
                historico[video_id] = hoje_str      # Memória do mês (salva o ID e a data de hoje)
                
                lista_do_pais.append(f"{titulo}; {link}")
                tem_novidade = True

        try:
            req_geral = youtube.videos().list(
                part="snippet,contentDetails,statistics", chart="mostPopular", regionCode=region, maxResults=50
            ).execute()
            processar_itens(req_geral.get('items', []))
            
            req_musica = youtube.videos().list(
                part="snippet,contentDetails,statistics", chart="mostPopular", regionCode=region, videoCategoryId='10', maxResults=30
            ).execute()
            processar_itens(req_musica.get('items', []))
            
            if lista_do_pais:
                for linha in lista_do_pais:
                    print(linha)
            else:
                print("  (Sem novidades inéditas)")

        except Exception as e:
            print(f"Erro na região {region}: {e}")

    # Salva o arquivo atualizado e limpo
    salvar_historico_limpo(historico)

if __name__ == "__main__":
    get_filtered_videos()
