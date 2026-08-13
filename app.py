"""Dashboard interativo de evolução da manutenção a partir de um arquivo Excel.

A fonte é sempre a aba ``Dados``. Cada linha é uma coleta do total de chamados
em aberto: ela não representa chamados novos e, portanto, não deve ser somada.
"""

from io import BytesIO
import unicodedata

import pandas as pd
import plotly.graph_objects as go
import streamlit as st


st.set_page_config(page_title="Evolução da Manutenção", page_icon="🔧", layout="wide")


def sem_acento(valor: str) -> str:
    """Padroniza textos para comparações, ignorando maiúsculas e acentos."""
    return "".join(c for c in unicodedata.normalize("NFD", str(valor).lower()) if unicodedata.category(c) != "Mn")


@st.cache_data(show_spinner="Carregando base de dados...")
def carregar_excel(conteudo: bytes, aba: str) -> pd.DataFrame:
    """Lê a tabela principal, ignorando títulos e tabelas dinâmicas laterais."""
    # Lê a aba sem cabeçalho pois existem título e tabela dinâmica nela.
    bruto = pd.read_excel(BytesIO(conteudo), sheet_name=aba, header=None)

    # A linha que contém "Data" é o cabeçalho da base. No arquivo atual ela
    # fica abaixo do título e antes de uma tabela dinâmica à direita.
    linhas_data = bruto.index[
        bruto.apply(lambda linha: linha.astype(str).str.strip().str.lower().eq("data").any(), axis=1)
    ].tolist()
    if not linhas_data:
        raise ValueError("Não encontrei o cabeçalho da tabela principal (coluna 'Data').")

    # Usa a primeira ocorrência de "Data" como início da tabela principal.
    cabecalho = linhas_data[0]
    primeira_data = bruto.iloc[cabecalho].astype(str).str.strip().str.lower().eq("data").idxmax()
    fim = primeira_data
    # Colunas vazias após a base separam a tabela principal das tabelas auxiliares.
    while fim < bruto.shape[1] and pd.notna(bruto.iloc[cabecalho, fim]):
        fim += 1

    # Recorta somente a base: da primeira coluna "Data" até a primeira coluna vazia.
    dados = bruto.iloc[cabecalho + 1:, primeira_data:fim].copy()
    dados.columns = [str(coluna).strip() for coluna in bruto.iloc[cabecalho, primeira_data:fim]]
    dados = dados.dropna(how="all").reset_index(drop=True)
    return dados


def encontrar_datas(df: pd.DataFrame) -> list[str]:
    # Nunca testa colunas numéricas como data: números como 145 são convertidos
    # pelo pandas em datas de 1970, causando gráficos incorretos.
    return [
        coluna for coluna in df.columns
        if any(palavra in sem_acento(coluna) for palavra in ("data", "date", "dia"))
    ]


# -----------------------------------------------------------------------------
# FRONT-END: o CSS abaixo é injetado pelo Markdown do Streamlit.
# Altere as cores aqui para dar a identidade visual que desejar ao dashboard.
# -----------------------------------------------------------------------------
st.markdown("""
<style>
    :root {
        --azul-escuro: #273583;
        --azul-claro: #009FE3;
        --amarelo: #F6C000;
        --borda: #E8EBF5;
    }

    .stApp { background: #FFFFFF; }
    .block-container { padding-top: 1.5rem; padding-bottom: 2rem; max-width: 1400px; }

    /* Cabeçalho com elementos decorativos nas cores da marca. */
    .bp-header {
        background: var(--azul-escuro); border-radius: 0 0 24px 24px;
        /* Sem margem negativa: ela fazia o topo do título ser recortado. */
        padding: 28px 36px; margin: 0 0 2rem 0;
        position: relative; overflow: hidden;
    }
    .bp-header::before {
        content: ""; position: absolute; width: 220px; height: 220px;
        border: 8px solid var(--amarelo); border-radius: 50%; right: -90px; top: -130px;
    }
    .bp-header::after {
        content: ""; position: absolute; width: 180px; height: 180px;
        background: var(--azul-claro); border-radius: 50%; right: 40px; bottom: -150px;
    }
    .bp-header > div { position: relative; z-index: 1; }
    .bp-title { color: #FFFFFF; font-size: 38px; font-weight: 800; letter-spacing: -1px; }
    .bp-subtitle { color: #FFFFFF; opacity: .9; font-size: 17px; margin-top: 6px; }
    .bp-potato { position: absolute !important; right: 70px; top: 25px; font-size: 52px; }

    /* Cartões dos indicadores. */
    [data-testid="stMetric"] {
        background: #FFFFFF; border: 2px solid var(--borda); border-radius: 18px;
        padding: 18px 20px; box-shadow: 0 4px 12px rgba(39, 53, 131, .08);
    }
    [data-testid="stMetricLabel"], [data-testid="stMetricValue"] {
        color: var(--azul-escuro) !important; font-weight: 800 !important;
    }
    [data-testid="stMetricDelta"] { font-weight: 700 !important; }

    /* Abas, tabela e textos. */
    .stTabs [data-baseweb="tab-list"] { gap: 8px; border-bottom: 2px solid var(--borda); }
    /* Largura e respiro das abas. Usa o seletor role porque ele é estável
       mesmo quando o Streamlit muda os elementos HTML internos. */
    .stTabs [role="tab"] {
        color: var(--azul-escuro) !important;
        font-weight: 700 !important;
        flex: 0 0 172px !important;
        min-width: 172px !important;
        min-height: 52px !important;
        padding: 14px 22px !important;
        box-sizing: border-box !important;
        justify-content: center !important;
    }
    .stTabs [aria-selected="true"] {
        background: var(--azul-escuro); color: #FFFFFF !important;
        border-radius: 12px 12px 0 0;
    }
    .stTabs [data-baseweb="tab-highlight"] { background: var(--amarelo); height: 4px; }
    [data-testid="stDataFrame"] { border: 1px solid var(--borda); border-radius: 14px; overflow: hidden; }
    h1, h2, h3 { color: var(--azul-escuro); }

    @media (max-width: 900px) {
        .bp-title { font-size: 28px; }
        .bp-header { padding: 24px; }
        .bp-potato { display: none; }
    }
</style>
""", unsafe_allow_html=True)

# Cabeçalho visual: HTML dentro de Markdown, apenas para apresentação.
st.markdown("""
<div class="bp-header">
    <div class="bp-potato">🥔🔧</div>
    <div class="bp-title">Evolução dos Chamados de Manutenção</div>
    <div class="bp-subtitle">Acompanhamento mensal e semanal dos chamados em aberto.</div>
</div>
""", unsafe_allow_html=True)

# O upload é processado somente em memória: o app não grava o arquivo em disco.
arquivo_enviado = st.file_uploader(
    "Envie a planilha de evolução da manutenção",
    type=["xlsx"],
    help="O arquivo é usado apenas durante esta sessão e não é salvo pelo dashboard.",
)
if not arquivo_enviado:
    st.info("Envie um arquivo Excel (.xlsx) para gerar o dashboard.")
    st.stop()

conteudo = arquivo_enviado.getvalue()
nome_arquivo = arquivo_enviado.name

# Confere se o arquivo possui a aba obrigatória, chamada Dados.
abas = pd.ExcelFile(BytesIO(conteudo)).sheet_names
if "Dados" not in abas:
    st.error("O arquivo precisa ter uma aba chamada `Dados`.")
    st.stop()
aba = "Dados"
# Lê e limpa somente a tabela principal da aba Dados.
try:
    df_original = carregar_excel(conteudo, aba)
except ValueError as erro:
    st.error(str(erro))
    st.info("Selecione a aba `Dados`, que contém a base utilizada pelo dashboard.")
    st.stop()

if df_original.empty:
    st.warning("A aba selecionada não contém dados.")
    st.stop()

# Identifica a coluna Data e converte colunas formadas só por números.
datas = encontrar_datas(df_original)
for coluna in df_original.columns:
    if coluna not in datas:
        convertido = pd.to_numeric(df_original[coluna], errors="coerce")
        # Só troca a coluna quando todos os valores preenchidos são numéricos;
        # MÊS e SEMANA, por exemplo, continuam como texto.
        if convertido.notna().sum() == df_original[coluna].notna().sum():
            df_original[coluna] = convertido
numericas = df_original.select_dtypes(include="number").columns.tolist()
if not datas or not numericas:
    st.error("Não encontrei uma coluna de data e uma coluna numérica na aba selecionada.")
    st.dataframe(df_original.head(20), use_container_width=True)
    st.stop()

# Usa a coluna Data encontrada na base.
data_coluna = datas[0]
# Procura automaticamente CHAMADOS EM ABERTO entre as colunas numéricas.
indice_chamados = next(
    (i for i, coluna in enumerate(numericas) if "chamado" in sem_acento(coluna)), 0
)
indicador = numericas[indice_chamados]
# Cria colunas internas, usadas apenas nos cálculos e não exibidas na tabela final.
df = df_original.copy()
df["_data"] = pd.to_datetime(df[data_coluna], errors="coerce", dayfirst=True)
df = df.dropna(subset=["_data", indicador])

if df.empty:
    st.error("Não há registros válidos para a data e indicador selecionados.")
    st.stop()

# Ordena da coleta mais antiga para a mais recente e identifica o mês de cada uma.
df = df.sort_values("_data")
df["_mes"] = df["_data"].dt.to_period("M").dt.to_timestamp()

# Série semanal: uma barra para cada data de coleta.
serie_semanal = df.groupby("_data", as_index=False)[indicador].mean().sort_values("_data")
# Série mensal: média de todas as coletas realizadas dentro de cada mês.
serie_mensal = df.groupby("_mes", as_index=False)[indicador].mean().sort_values("_mes")
# Valor da última coleta = quantidade atual de chamados em aberto.
atual = serie_semanal.iloc[-1][indicador]
anterior = serie_semanal.iloc[-2][indicador] if len(serie_semanal) > 1 else None
ultima_data = serie_semanal.iloc[-1]["_data"]
# O "mês atual" e o "ano atual" são os da última coleta disponível no arquivo.
mes_atual = ultima_data.to_period("M")
ano_atual = ultima_data.year
# Média semanal: considera somente as coletas do mês mais recente.
media_semanal_mes = serie_semanal[
    serie_semanal["_data"].dt.to_period("M") == mes_atual
][indicador].mean()
# Mantém apenas as médias mensais do ano da última coleta.
serie_mensal_ano_atual = serie_mensal[serie_mensal["_mes"].dt.year == ano_atual]
# Média mensal anual: média entre todos os meses registrados no ano atual.
media_anual = serie_mensal_ano_atual[indicador].mean()

def numero(valor: float) -> str:
    """Formata quantidades no padrão brasileiro: 1.250 em vez de 1,250."""
    return f"{valor:,.0f}".replace(",", ".")


MESES_PT = (
    "janeiro", "fevereiro", "março", "abril", "maio", "junho",
    "julho", "agosto", "setembro", "outubro", "novembro", "dezembro",
)

# Cria quatro cartões no topo da página.
c1, c2, c3, c4 = st.columns(4)
c1.metric(
    "Chamados atuais", numero(atual),
    None if anterior is None else f"{atual - anterior:+.0f} vs. coleta anterior",
)
c2.metric(
    f"Média semanal — {MESES_PT[mes_atual.month - 1].title()}",
    numero(media_semanal_mes),
    "média das coletas do mês atual",
)
c3.metric(
    f"Média mensal — {ano_atual}",
    numero(media_anual),
    "média de todos os meses do ano atual",
)
c4.metric("Última atualização", ultima_data.strftime("%d/%m/%Y"))

mensal, semanal, detalhes = st.tabs(["📅 Evolução anual", "📈 Evolução semanal", "📋 Dados"])

def grafico_evolucao(serie: pd.DataFrame, chave: str, rotulo: str, descricao: str, periodo: str):
    """Monta um gráfico de barras e inclui rótulos visíveis no PNG baixado."""
    if periodo == "semanal":
        # No semanal, o eixo mostra a data exata de cada coleta.
        rotulos_eixo = serie[chave].dt.strftime("%d/%m/%Y")
        cor = "#009FE3"
        texto_hover = "%{x}<br><b>%{y:.0f} chamados</b>"
    else:
        # No anual, o eixo mostra mês e ano; o valor é a média daquele mês.
        rotulos_eixo = serie[chave].apply(lambda data: f"{MESES_PT[data.month - 1].title()}<br>{data.year}")
        cor = "#F6C000"
        texto_hover = "%{x}<br><b>Média: %{y:.0f} chamados</b>"

    # Cria o gráfico de colunas, com o valor escrito acima de cada barra.
    fig = go.Figure()
    fig.add_trace(go.Bar(
        x=rotulos_eixo,
        y=serie[indicador],
        marker_color=cor,
        text=serie[indicador].map(numero),
        textposition="outside",
        textfont=dict(size=15, color="#1f2937"),
        hovertemplate=texto_hover + "<extra></extra>",
    ))
    # Define título, cores, margens e eixo começando em zero.
    fig.update_layout(
        title=dict(text=rotulo, font=dict(size=22, color="#273583")),
        height=460,
        margin=dict(l=10, r=10, t=70, b=25),
        xaxis_title=None,
        yaxis_title=descricao,
        yaxis=dict(rangemode="tozero", gridcolor="#e2e8f0"),
        plot_bgcolor="white",
        showlegend=False,
    )
    # Exibe o gráfico e habilita o ícone de câmera para exportar PNG em 2x.
    st.plotly_chart(
        fig,
        use_container_width=True,
        config={
            "displaylogo": False,
            # Mantém a barra de ferramentas (incluindo a câmera) sempre visível.
            "displayModeBar": True,
            "toImageButtonOptions": {"format": "png", "filename": rotulo.lower().replace(" ", "_"), "scale": 2},
        },
    )
    # O aviso aparece somente nas abas que têm gráfico e botão de câmera.
    st.info("📷 Para baixar este gráfico: clique no ícone de câmera no canto superior direito.")

with mensal:
    # Exibe apenas os meses do ano da última coleta.
    st.caption(f"Média dos chamados em aberto nas coletas realizadas em cada mês de {ano_atual}.")
    grafico_evolucao(serie_mensal_ano_atual, "_mes", "Média mensal de chamados em aberto", "Média de chamados", "anual")

with semanal:
    # Exibe cada coleta semanal registrada na base.
    st.caption("Quantidade de chamados em aberto registrada em cada coleta semanal.")
    grafico_evolucao(serie_semanal, "_data", "Evolução semanal de chamados em aberto", "Chamados em aberto", "semanal")

with detalhes:
    # Mostra a base usada, omitindo as colunas internas _data e _mes.
    st.caption(f"Fonte: {nome_arquivo} · Aba: {aba}")
    st.dataframe(df.drop(columns=["_data", "_mes"]), use_container_width=True, height=420)
