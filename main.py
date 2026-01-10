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
    # Data de corte: Hoje - 30 dias
    data_corte = (datetime.now() - timedelta(days=30)).strftime('%Y-%m-%d')
    novo_historico = {}

    for vid, dados in historico_dict.items():
        if " || " in dados:
            data_do_registro = dados.split(' || ')[0]
        else:
            data_do_registro = dados # Formato antigo
            
        if data_do_registro > data_corte:
            novo_historico[vid] = dados

    with open(ARQUIVO_HISTORICO, 'w', encoding='utf-8') as f:
        json.dump(novo_historico, f, indent=2, ensure_ascii=False)

# Função auxiliar para limpar título (usada tanto no scan quanto no reparo)
def limpar_titulo(snippet):
    titulo = snippet['title']
    descricao = snippet.get('description', '')

    # Lógica do Art Track (Provided to YouTube by)
    if 'Provided to YouTube by' in descricao:
        linhas = descricao.split('\n')
        for i, linha in enumerate(linhas):
            if 'Provided to YouTube by' in linha and (i + 1) < len(linhas):
                linha_abaixo = linhas[i+1].strip()
                if linha_abaixo:
                    titulo = linha_abaixo
                    break
    
    return titulo.replace(';', '')

# --- NOVA FUNÇÃO: REPARAR DADOS ANTIGOS ---
def reparar_historico_antigo(youtube, historico):
    ids_para_arrumar = []
    
    # 1. Identifica quem está no formato antigo (só data, sem " || ")
    for vid, dados in historico.items():
        if " || " not in dados:
            ids_para_arrumar.append(vid)
    
    if not ids_para_arrumar:
        return # Nada para fazer
    
    print(f"Detectados {len(ids_para_arrumar)} registros antigos. Atualizando nomes...")

    # O YouTube aceita no máximo 50 IDs por vez. Vamos fazer em lotes.
    for i in range(0, len(ids_para_arrumar), 50):
        lote = ids_para_arrumar[i:i+50]
        ids_string = ",".join(lote)
        
        try:
            req = youtube.videos().list(part="snippet", id=ids_string).execute()
            
            for item in req.get('items', []):
                vid = item['id']
                snippet = item['snippet']
                
                # Reaproveita a data original que estava salva
                data_original = historico[vid]
                
                # Pega o título novo formatado
                titulo_novo = limpar_titulo(snippet)
                link = f"https://www.youtube.com/watch?v={vid}"
                
                # Atualiza o dicionário
                historico[vid] = f"{data_original} || {titulo_novo}; {link}"
                
        except Exception as e:
            print(f"Erro ao tentar reparar lote de vídeos: {e}")

# --- FUNÇÃO PRINCIPAL ---
def get_filtered_videos():
    if not API_KEY:
        print("ERRO: API Key não encontrada.")
        return

    youtube = build('youtube', 'v3', developerKey=API_KEY)
    data_limite_postagem = datetime.now(timezone.utc) - timedelta(days=5)
    hoje_str = datetime.now().strftime('%Y-%m-%d')
    
    historico = carregar_historico()
    
    # 1. Tenta consertar o histórico antigo antes de começar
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
                
                # Usa a função auxiliar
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

    # Salva tudo (os novos e os reparados)
    salvar_historico_limpo(historico)

if __name__ == "__main__":
    get_filtered_videos()
