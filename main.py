import os
import isodate
from googleapiclient.discovery import build
from datetime import datetime, timedelta, timezone

# 1. Configuração
API_KEY = os.environ.get('YOUTUBE_API_KEY')
REGIONS = ['US', 'FR', 'NL', 'DE', 'IT', 'PT', 'BR']
ARQUIVO_HISTORICO = 'history.txt' # Mudou para .txt

def carregar_historico():
    historico = {}
    if os.path.exists(ARQUIVO_HISTORICO):
        with open(ARQUIVO_HISTORICO, 'r', encoding='utf-8') as f:
            for linha in f:
                linha = linha.strip()
                if not linha: continue
                
                # A linha é: ID; DADOS...
                # Vamos separar na primeira ocorrência de "; "
                partes = linha.split('; ', 1)
                
                if len(partes) == 2:
                    vid_id = partes[0]
                    dados = partes[1]
                    historico[vid_id] = dados
    return historico

def salvar_historico_limpo(historico_dict):
    data_corte = (datetime.now() - timedelta(days=30)).strftime('%Y-%m-%d')
    
    with open(ARQUIVO_HISTORICO, 'w', encoding='utf-8') as f:
        for vid, dados in historico_dict.items():
            # Extrai a data para verificar validade
            # O formato em 'dados' é: "2026-01-10 || Título..."
            if " || " in dados:
                data_do_registro = dados.split(' || ')[0]
            else:
                data_do_registro = dados
            
            # Só salva se for recente
            if data_do_registro > data_corte:
                # AQUI É A MÁGICA DO FORMATO QUE VOCÊ QUER:
                # ID; Data || Título; Link
                f.write(f"{vid}; {dados}\n")

def limpar_titulo(snippet):
    titulo = snippet['title']
    descricao = snippet.get('description', '')
    
    # Lógica da 3ª linha (Art Tracks)
    linhas = descricao.split('\n')
    if len(linhas) >= 3 and 'Provided to YouTube by' in linhas[0]:
        terceira_linha = linhas[2].strip()
        if terceira_linha:
            titulo = terceira_linha
            
    return titulo.replace(';', '')

def reparar_historico_antigo(youtube, historico):
    # Essa função adapta dados velhos para o novo formato se necessário
    ids_para_arrumar = []
    
    for vid, dados in historico.items():
        if " || " not in dados:
            ids_para_arrumar.append(vid)
    
    if not ids_para_arrumar: return

    for i in range(0, len(ids_para_arrumar), 50):
        lote = ids_para_arrumar[i:i+50]
        ids_string = ",".join(lote)
        try:
            req = youtube.videos().list(part="snippet", id=ids_string).execute()
            for item in req.get('items', []):
                vid = item['id']
                data_orig = historico[vid]
                titulo = limpar_titulo(item['snippet'])
                link = f"https://www.youtube.com/watch?v={vid}"
                historico[vid] = f"{data_orig} || {titulo}; {link}"
        except: pass

def get_filtered_videos():
    if not API_KEY:
        print("ERRO: API Key não encontrada.")
        return

    youtube = build('youtube', 'v3', developerKey=API_KEY)
    data_limite_postagem = datetime.now(timezone.utc) - timedelta(days=5)
    hoje_str = datetime.now().strftime('%Y-%m-%d')
    
    historico = carregar_historico()
    
    # Reparo (caso tenha sobrado lixo antigo)
    reparar_historico_antigo(youtube, historico)
    
    ids_sessao_atual = set()

    print(f"--- RELATORIO UNIFICADO: {datetime.now().strftime('%d/%m/%Y')} ---\n")

    for region in REGIONS:
        print(f"=== VENDO REGIÃO: {region} ===")
        lista_do_pais = []

        def processar_itens(items):
            for item in items:
                video_id = item['id']
                
                if video_id in ids_sessao_atual: continue
                if video_id in historico: continue
                
                snippet = item['snippet']
                content = item['contentDetails']
                stats = item['statistics']
                
                views = int(stats.get('viewCount', 0))
                if region != 'BR' and views < 10000: continue
                
                if snippet.get('categoryId') != '10': continue
                
                try:
                    publicado_em = datetime.fromisoformat(snippet['publishedAt'].replace('Z', '+00:00'))
                    if publicado_em < data_limite_postagem: continue
                except: continue
                    
                duracao = isodate.parse_duration(content['duration'])
                if duracao.total_seconds() > (20 * 60): continue
                
                # Limpeza de título
                titulo_final = limpar_titulo(snippet)
                link = f"https://www.youtube.com/watch?v={video_id}"
                
                # Formata a parte de dados (Direita do ponto e vírgula)
                info_completa = f"{hoje_str} || {titulo_final}; {link}"
                
                ids_sessao_atual.add(video_id)
                historico[video_id] = info_completa
                
                lista_do_pais.append(f"{titulo_final}; {link}")

        try:
            req_geral = youtube.videos().list(part="snippet,contentDetails,statistics", chart="mostPopular", regionCode=region, maxResults=50).execute()
            processar_itens(req_geral.get('items', []))
            
            req_musica = youtube.videos().list(part="snippet,contentDetails,statistics", chart="mostPopular", regionCode=region, videoCategoryId='10', maxResults=30).execute()
            processar_itens(req_musica.get('items', []))
            
            if lista_do_pais:
                for linha in lista_do_pais:
                    print(linha)
            else:
                print("  (Sem novidades inéditas)")

        except Exception as e:
            print(f"Erro na região {region}: {e}")

    salvar_historico_limpo(historico)

if __name__ == "__main__":
    get_filtered_videos()
