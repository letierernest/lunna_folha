import streamlit as st
import pandas as pd
import io
from PIL import Image
import os

# 1. Configuração e Estilo (Mantidos)
st.set_page_config(page_title="Evora AI - Reconciliador", layout="wide")

st.markdown("""
    <style>
    .stApp { background-color: #f5f7f9; }
    .stButton>button {
        background-color: #1E3A8A !important;
        color: white !important;
        border-radius: 8px;
        width: 100%;
    }
    </style>
    """, unsafe_allow_html=True)

# Cabeçalho e Logo
try:
    caminho_logo = os.path.join("backend", "static", "logo.png")
    logo = Image.open(caminho_logo)
    st.image(logo, width=220)
except:
    st.title("💠 Evora AI Solutions")

st.subheader("Evora AI Solutions: Plataforma Inteligente de Reconciliação de Folha")
st.markdown("---")

# --- FUNÇÃO AUXILIAR DE NORMALIZAÇÃO ---
def limpar_id(valor):
    """Remove zeros à esquerda e qualquer caractere que não seja número"""
    s = "".join(filter(str.isdigit, str(valor)))
    return s.lstrip('0')

# --- SIDEBAR ---
st.sidebar.header("📂 1. Upload de Arquivos")
cadastro_file = st.sidebar.file_uploader("1. Arquivo de Cadastro (XLS/XLSX)", type=['xls', 'xlsx'])
retorno_file = st.sidebar.file_uploader("2. Arquivo RETORNO.txt (Base Principal)", type=['txt'])
operadoras_files = st.sidebar.file_uploader("3. Arquivos das Operadoras (Columbia, Icatu...)", type=['txt'], accept_multiple_files=True)

# --- LÓGICA DE CRUZAMENTO ---
if st.sidebar.button("🚀 Iniciar Cruzamento"):
    if cadastro_file and retorno_file:
        try:
            with st.spinner('Sincronizando IDs pela posição das colunas...'):
                # 1. LER CADASTRO (Forçamos a primeira coluna como string)
                df_cad = pd.read_excel(cadastro_file, engine='openpyxl')

                # PEGANDO A PRIMEIRA COLUNA INDEPENDENTE DO NOME
                df_cad['ID_MATCH'] = df_cad.iloc[:, 0].astype(str).str.strip().str.replace(r'\.0$', '', regex=True)
                # NOVA COLUNA NORMALIZADA PARA COMPARAÇÃO
                df_cad['ID_MATCH_LIMPO'] = df_cad['ID_MATCH'].apply(limpar_id)

                # 2. MAPEAMENTO DE OPERADORAS (nome do arquivo -> set de IDs)
                mapa_operadoras = {}  # id -> nome da operadora (para compatibilidade antiga, mas não será usado)
                operadora_ids = {}  # nome da operadora -> set de ids
                if operadoras_files:
                    operadora_valores = {}
                    for op_file in operadoras_files:
                        nome_arquivo = op_file.name.lower()
                        id_valor_map = {}
                        linhas = op_file.read().decode('iso-8859-1').splitlines()
                        for l_op in linhas:
                            if len(l_op) >= 18:
                                id_op_bruto = l_op[2:14]
                                id_op_limpo = limpar_id(id_op_bruto)
                                valor_raw = l_op[-6:].strip()
                                if valor_raw.isdigit():
                                    valor = float(valor_raw) / 100.0
                                    if id_op_limpo:
                                        id_valor_map[id_op_limpo] = valor
                        operadora_valores[nome_arquivo] = id_valor_map
                        op_file.seek(0)

                # 3. PROCESSAR RETORNO.TXT
                linhas_ret = retorno_file.read().decode('iso-8859-1').splitlines()
                dados_finais = []
                encontrados = 0

                for linha in linhas_ret:
                    if len(linha) < 12: continue

                    # Separação dos blocos conforme exemplo fornecido
                    partes = linha.strip().split()
                    if len(partes) < 3:
                        continue  # Linha mal formatada

                    bloco1 = partes[0]
                    bloco2 = partes[1]
                    contrato_bloco = partes[2]

                    # ID: 12 primeiros dígitos do bloco1
                    id_txt_bruto = bloco1[:12].strip()
                    id_txt_limpo = limpar_id(id_txt_bruto)

                    # Busca no cadastro
                    pessoa = df_cad[df_cad['ID_MATCH_LIMPO'] == id_txt_limpo]
                    if not pessoa.empty:
                        encontrados += 1
                        info = pessoa.iloc[0]

                        # Término: 6 primeiros dígitos do bloco2
                        termino_raw = bloco2[:6]
                        termino = "" if termino_raw == "000000" else termino_raw

                        # Valor enviado: 9 dígitos após término
                        valor_enviado_raw = bloco2[6:15]
                        valor_enviado = float(valor_enviado_raw) / 100 if valor_enviado_raw.isdigit() else 0.0

                        # Efetuado: 9 dígitos após valor enviado
                        efetuado_raw = bloco2[15:24]
                        efetuado = float(efetuado_raw) / 100 if efetuado_raw.isdigit() else 0.0

                        # Rejeitado: 9 dígitos após efetuado
                        rejeitado_raw = bloco2[24:33]
                        rejeitado = float(rejeitado_raw) / 100 if rejeitado_raw.isdigit() else 0.0

                        # CPF: 11 primeiros dígitos do contrato_bloco
                        cpf_extraido = contrato_bloco[:11]

                        # Contrato: 7 dígitos após o CPF
                        contrato_extraido = contrato_bloco[11:18]

                        # Inicializa todas as colunas das operadoras com '-'
                        row = {
                            'Mov': '02/2026',
                            'IdFuncional': id_txt_bruto,
                            'CPF': cpf_extraido,
                            'Nome': info.get('Nome', info.get('NOME', '')),
                            'Código': info.get('Código', info.get('Codigo', '')),
                            'Contrato': contrato_extraido,
                            'Término': termino,
                            'Rejeitado': f"{rejeitado:,.2f}".replace('.', ',').replace(',', '.', 1).replace('.', ','),
                            'Efetuado': f"{efetuado:,.2f}".replace('.', ',').replace(',', '.', 1).replace('.', ','),
                            'Afafe': '-', 'Columbia': '-', 'Icatu': '-', 'Icatu I': '-',
                            'Icatu II': '-', 'Icatu IV': '-', 'PortoSelle': '-', 'Devolver': '-'
                        }

                        # Preencher a coluna da operadora correta com o valor do arquivo da operadora (busca flexível)
                        id_limpo = limpar_id(id_txt_bruto)
                        for arq_nome, id_valor_map in operadora_valores.items():
                            for col_name in row.keys():
                                # Se o nome da coluna (ex: Icatu) estiver dentro do nome do arquivo (ex: icatu_judiciario.txt)
                                if col_name.lower().replace(' ', '') in arq_nome.replace(' ', '') and id_limpo in id_valor_map:
                                    valor_op = id_valor_map[id_limpo]
                                    row[col_name] = f"{valor_op:,.2f}".replace(',', 'X').replace('.', ',').replace('X', '.')

                        dados_finais.append(row)

                # --- EXIBIÇÃO FINAL ---
                if encontrados > 0:
                    df_res = pd.DataFrame(dados_finais)
                    st.success(f"✅ Evora AI: {encontrados} correspondências encontradas!")

                    # Formatação condicional: linhas com rejeitado > 0 ficam vermelhas
                    def highlight_rejeitado(row):
                        try:
                            valor_str = str(row['Rejeitado']).strip()
                            # Corrige casos como '1,660,00' para '1660.00'
                            if valor_str.count(',') == 2:
                                partes = valor_str.split(',')
                                valor_str = partes[0] + partes[1] + '.' + partes[2]
                            else:
                                valor_str = valor_str.replace('.', '').replace(',', '.')
                            valor = float(valor_str)
                        except Exception:
                            valor = 0.0
                        color = 'background-color: #ffcccc' if valor > 0.00001 else ''
                        return [color] * len(row)

                    st.dataframe(
                        df_res.style.apply(highlight_rejeitado, axis=1),
                        width='stretch'
                    )

                    output = io.BytesIO()
                    df_res.to_excel(output, index=False)
                    st.download_button("📥 Baixar Relatório Final", output.getvalue(), "Reconciliacao_Final.xlsx")
                else:
                    # DEBUG PARA VOCÊ VER O QUE ESTÁ ACONTECENDO
                    primeiro_excel = df_cad['ID_MATCH'].iloc[0] if not df_cad.empty else "Vazio"
                    st.warning(f"⚠️ Sem match. TXT lido: '{id_txt_bruto}' | Excel lido: '{primeiro_excel}'")
        
        except Exception as e:
            st.error(f"Erro técnico: {e}")