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
        with open(ARQUIVO_HISTORICO, 'r', encoding='utf-8') as f:
            return json.load(f)
    return {}

def salvar_historico_limpo(historico_dict):
    data_corte = (datetime.now() - timedelta(days=30)).strftime('%Y-%m-%d')
    novo_historico = {}

    for vid, dados in historico_dict.items():
        if " || " in dados:
            data_do_registro = dados.split(' || ')[0]
        else:
            data_do_registro = dados
            
        if data_do_registro > data_corte:
            novo_historico[vid] = dados

    with open(ARQUIVO_HISTORICO, 'w', encoding='utf-8') as f:
        json.dump(novo_historico, f, indent=2, ensure_ascii=False)

# --- FUNÇÃO DE LIMPEZA ATUALIZADA (LÓGICA DA 3ª LINHA) ---
def limpar_titulo(snippet):
    titulo = snippet['title']
    descricao = snippet.get('description', '')
    
    # Divide a descrição em linhas
    linhas = descricao.split('\n')
    
    # Se tiver conteúdo suficiente e a primeira linha for a do "Provided"
    if len(linhas) >= 3 and 'Provided to YouTube by' in linhas[0]:
        # Pega a terceira linha (índice 2), removendo espaços extras
        terceira_linha = linhas[2].strip()
        
        # Só substitui se a terceira linha não estiver vazia
        if terceira_linha:
            titulo = terceira_linha
            
    return titulo.replace(';', '')

# --- REPARO DE DADOS ANTIGOS ---
def reparar_historico_antigo(youtube, historico):
    ids_para_arrumar = []
    
    # Procura registros antigos (formato antigo OU Art Tracks que foram salvos errado)
    # Aqui, se você quiser forçar a re-verificação de TUDO, pode tirar o filtro,
    # mas por padrão vamos focar em quem não tem o " || "
    for vid, dados in historico.items():
        if " || " not in dados:
            ids_para_arrumar.append(vid)
    
    if not ids_para_arrumar:
        return
    
    print(f"Detectados {len(ids_para_arrumar)} registros para reparo/atualização...")

    for i in range(0, len(ids_para_arrumar), 50):
        lote = ids_para_arrumar[i:i+50]
        ids_string = ",".join(lote)
        
        try:
            req = youtube.videos().list(part="snippet", id=ids_string).execute()
            
            for item in req.get('items', []):
                vid = item['id']
                snippet = item['snippet']
                
                # Mantém a data original, mas atualiza o título com a nova lógica
                data_original = historico[vid].split(' || ')[0] if " || " in historico[vid] else historico[vid]
                
                titulo_novo = limpar_titulo(snippet)
                link = f"https://www.youtube.com/watch?v={vid}"
                
                historico[vid] = f"{data_original} || {titulo_novo}; {link}"
                
        except Exception as e:
            print(f"Erro ao reparar lote: {e}")

# --- EXECUÇÃO PRINCIPAL ---
def get_filtered_videos():
    if not API_KEY:
        print("ERRO: API Key não encontrada.")
        return

    youtube = build('youtube', 'v3', developerKey=API_KEY)
    data_limite_postagem = datetime.now(timezone.utc) - timedelta(days=5)
    hoje_str = datetime.now().strftime('%Y-%m-%d')
    
    historico = carregar_historico()
    
    # Executa o reparo antes de começar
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
                
                # Aplica a limpeza de título (nova lógica da linha 3)
                titulo_final = limpar_titulo(snippet)
                link = f"https://www.youtube.com/watch?v={video_id}"
                
                info_completa = f"{hoje_str} || {titulo_final}; {link}"
                
                ids_sessao_atual.add(video_id)
                historico[video_id] = info_completa
                
                lista_do_pais.append(f"{titulo_final}; {link}")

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

    salvar_historico_limpo(historico)

if __name__ == "__main__":
    get_filtered_videos()
