import io
import pandas as pd
import requests
import streamlit as st
import plotly.express as px

# 1. 페이지 기본 설정
st.set_page_config(
    page_title="GitHub 데이터 자동 분석 대시보드",
    page_icon="📊",
    layout="wide"
)

st.title("📊 GitHub 파일 자동 로드 및 데이터 분석 대시보드")
st.markdown(
    "GitHub 저장소에 올라간 CSV/Excel 파일을 **자동으로 불러와 표, 기초 통계, 랭킹 및 다양한 차트**로 분석합니다."
)

# 2. GitHub 일반 URL을 Raw 파일 URL로 자동 변환
def convert_to_raw_url(url: str) -> str:
    url = url.strip()
    if "github.com" in url and "/blob/" in url:
        return url.replace("github.com", "raw.githubusercontent.com").replace("/blob/", "/")
    return url

# 3. 사이드바: GitHub URL 설정
st.sidebar.header("🔗 GitHub 데이터 연결")
default_github_url = "https://raw.githubusercontent.com/아이디/저장소이름/main/llm_benchmark_comparison_2025_2026.csv"
github_url = st.sidebar.text_input(
    "GitHub 파일 URL (일반 주소 또는 Raw 주소):",
    value=default_github_url,
    help="GitHub에서 파일 화면의 주소(blob 포함) 또는 Raw 주소를 그대로 붙여넣으세요."
)

st.sidebar.markdown("---")
st.sidebar.caption("💡 GitHub 연결 대신 직접 파일을 올려서 볼 수도 있습니다.")
uploaded_file = st.sidebar.file_uploader(
    "직접 업로드 (.csv, .xlsx, .xls)",
    type=["csv", "xlsx", "xls"]
)

# 4. 데이터 로드 함수
@st.cache_data(ttl=300)
def load_from_github(url: str) -> pd.DataFrame:
    raw_url = convert_to_raw_url(url)
    response = requests.get(raw_url, timeout=15)
    response.raise_for_status()
    content = response.content

    if raw_url.lower().endswith((".xlsx", ".xls")):
        return pd.read_excel(io.BytesIO(content))
    else:
        try:
            return pd.read_csv(io.BytesIO(content), encoding="utf-8")
        except UnicodeDecodeError:
            return pd.read_csv(io.BytesIO(content), encoding="cp949")

@st.cache_data
def load_from_upload(file) -> pd.DataFrame:
    if file.name.lower().endswith((".xlsx", ".xls")):
        return pd.read_excel(file)
    try:
        return pd.read_csv(file, encoding="utf-8")
    except UnicodeDecodeError:
        file.seek(0)
        return pd.read_csv(file, encoding="cp949")

df = None
source_label = ""

if uploaded_file is not None:
    try:
        df = load_from_upload(uploaded_file)
        source_label = f"직접 업로드: {uploaded_file.name}"
    except Exception as e:
        st.error(f"업로드 파일을 읽는 중 오류가 발생했습니다: {e}")
        st.stop()
else:
    if "아이디/저장소이름" in github_url or not github_url.strip():
        st.info(
            "👈 왼쪽 사이드바의 **GitHub 파일 URL** 칸에 실제 GitHub CSV/Excel 파일 주소를 입력하거나, "
            "코드 안의 `default_github_url`을 본인 저장소 주소로 수정해 주세요."
        )
        st.stop()
    try:
        df = load_from_github(github_url)
        source_label = f"GitHub 자동 로드: {convert_to_raw_url(github_url)}"
    except Exception as e:
        st.error(f"GitHub에서 파일을 불러오지 못했습니다: {e}")
        st.caption("저장소가 Public(공개)인지, URL과 파일 경로(branch명 `main`/`master` 등)가 맞는지 확인해 주세요.")
        st.stop()

st.success(f"✅ 데이터 로드 완료! ({df.shape[0]:,}행 × {df.shape[1]:,}열)")
st.caption(f"출처: `{source_label}`")

# 5. 사이드바 동적 필터 (LLM 데이터셋 컬럼이 있을 경우 자동 활성화)
st.sidebar.header("🔍 데이터 필터")
filtered_df = df.copy()

for col_name, label in [
    ("price_tier", "가격 등급 (price_tier)"),
    ("type", "모델 유형 (type)"),
    ("open_source", "오픈소스 여부 (open_source)"),
    ("Range type", "사거리 유형 (Range type)"),
    ("Resource type", "자원 유형 (Resource type)")
]:
    if col_name in filtered_df.columns:
        options = filtered_df[col_name].dropna().unique().tolist()
        selected = st.sidebar.multiselect(label, options, default=options)
        if selected:
            filtered_df = filtered_df[filtered_df[col_name].isin(selected)]

# 6. 핵심 요약 지표 (KPI)
numeric_cols = filtered_df.select_dtypes(include=["number"]).columns.tolist()
kpi_cols = st.columns(4)
kpi_cols[0].metric("총 행 수 (데이터 수)", f"{len(filtered_df):,}개")
kpi_cols[1].metric("총 컬럼 수", f"{filtered_df.shape[1]:,}개")

if "overall_benchmark_avg" in filtered_df.columns and len(filtered_df) > 0:
    kpi_cols[2].metric("평균 종합 벤치마크", f"{filtered_df['overall_benchmark_avg'].mean():.2f}")
elif len(numeric_cols) >= 1 and len(filtered_df) > 0:
    kpi_cols[2].metric(f"평균 {numeric_cols[0]}", f"{filtered_df[numeric_cols[0]].mean():.2f}")

if "input_price_per_1m" in filtered_df.columns and len(filtered_df) > 0:
    kpi_cols[3].metric("평균 입력 단가 ($/1M)", f"${filtered_df['input_price_per_1m'].mean():.2f}")
elif len(numeric_cols) >= 2 and len(filtered_df) > 0:
    kpi_cols[3].metric(f"평균 {numeric_cols[1]}", f"{filtered_df[numeric_cols[1]].mean():.2f}")

# 7. 데이터 표 및 기초 분석 탭
st.header("1. 데이터 표 및 기초 분석")
tab1, tab2, tab3 = st.tabs(["📋 데이터 표", "📈 기초 통계량", "🔍 결측치 및 컬럼 정보"])

with tab1:
    search_text = st.text_input("키워드 검색 (전체 텍스트 컬럼 대상):", "")
    view_df = filtered_df
    if search_text:
        mask = filtered_df.astype(str).apply(lambda col: col.str.contains(search_text, case=False, na=False)).any(axis=1)
        view_df = filtered_df[mask]
    st.dataframe(view_df, use_container_width=True, height=400)

with tab2:
    if numeric_cols:
        st.subheader("수치형 데이터 요약")
        st.dataframe(filtered_df[numeric_cols].describe().T.round(2), use_container_width=True)
    else:
        st.info("수치형 컬럼이 없습니다.")

with tab3:
    info_df = pd.DataFrame({
        "컬럼명": filtered_df.columns,
        "데이터 타입": filtered_df.dtypes.astype(str).values,
        "결측치 수": filtered_df.isnull().sum().values,
        "결측치 비율(%)": (filtered_df.isnull().sum().values / max(len(filtered_df), 1) * 100).round(2),
        "고유값 수": filtered_df.nunique().values
    })
    st.dataframe(info_df, use_container_width=True)

# 8. 데이터 시각화 (차트)
st.header("2. 데이터 시각화 (차트 분석)")
all_cols = filtered_df.columns.tolist()

c1, c2, c3, c4 = st.columns(4)
with c1:
    chart_type = st.selectbox(
        "차트 유형 선택",
        ["산점도 (Scatter)", "막대 차트 (Bar)", "선 차트 (Line)", "박스 플롯 (Box)", "히스토그램 (Histogram)", "파이 차트 (Pie)"]
    )
with c2:
    default_x = all_cols.index("input_price_per_1m") if "input_price_per_1m" in all_cols else 0
    x_col = st.selectbox("X축 (기준 컬럼)", all_cols, index=default_x)
with c3:
    y_options = numeric_cols if numeric_cols else all_cols
    default_y = y_options.index("overall_benchmark_avg") if "overall_benchmark_avg" in y_options else 0
    y_col = st.selectbox("Y축 (값 컬럼)", y_options, index=default_y)
with c4:
    color_options = ["없음"] + all_cols
    default_c = color_options.index("price_tier") if "price_tier" in color_options else 0
    color_col = st.selectbox("색상 구분 컬럼", color_options, index=default_c)

color_arg = None if color_col == "없음" else color_col
hover_cols = [c for c in ["model_name", "Name", "organization"] if c in all_cols] or None

try:
    if chart_type == "산점도 (Scatter)":
        fig = px.scatter(filtered_df, x=x_col, y=y_col, color=color_arg, hover_data=hover_cols, title=f"{x_col} vs {y_col}")
    elif chart_type == "막대 차트 (Bar)":
        fig = px.bar(filtered_df, x=x_col, y=y_col, color=color_arg, hover_data=hover_cols, title=f"{x_col}별 {y_col}")
    elif chart_type == "선 차트 (Line)":
        fig = px.line(filtered_df, x=x_col, y=y_col, color=color_arg, markers=True, title=f"{x_col}에 따른 {y_col} 추이")
    elif chart_type == "박스 플롯 (Box)":
        fig = px.box(filtered_df, x=x_col, y=y_col, color=color_arg, points="all", hover_data=hover_cols, title=f"{x_col}별 {y_col} 분포")
    elif chart_type == "히스토그램 (Histogram)":
        fig = px.histogram(filtered_df, x=y_col, color=color_arg, barmode="overlay", title=f"{y_col} 분포 히스토그램")
    elif chart_type == "파이 차트 (Pie)":
        fig = px.pie(filtered_df, names=x_col, title=f"{x_col} 구성 비율")

    st.plotly_chart(fig, use_container_width=True)
except Exception as e:
    st.warning(f"선택한 컬럼 조합으로 차트를 그릴 수 없습니다: {e}")

# 9. 상관관계 히트맵
if len(numeric_cols) >= 2:
    st.subheader("3. 수치형 변수 간 상관관계 히트맵")
    default_corr = numeric_cols[:8]
    selected_corr = st.multiselect("히트맵에 포함할 컬럼 선택:", numeric_cols, default=default_corr)
    if len(selected_corr) >= 2:
        corr_matrix = filtered_df[selected_corr].corr()
        fig_corr = px.imshow(
            corr_matrix,
            text_auto=".2f",
            color_continuous_scale="RdBu_r",
            aspect="auto",
            title="상관계수 히트맵"
        )
        st.plotly_chart(fig_corr, use_container_width=True)
