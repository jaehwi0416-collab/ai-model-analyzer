from pathlib import Path
import pandas as pd
import streamlit as st
import plotly.express as px

st.set_page_config(
    page_title="LLM 벤치마크 성능·가격 비교 대시보드",
    page_icon="🤖",
    layout="wide"
)

st.title("🤖 AI·LLM 모델 성능 및 가격 비교 대시보드")
st.markdown(
    "같은 경로(GitHub 저장소 루트)에 있는 `llm_benchmark_comparison_2025_2026.csv` 파일을 **자동으로 불러와** "
    "표, 기초 통계, 지표별 랭킹, 가격 대비 성능 산점도 및 상관계수 히트맵으로 분석합니다."
)

# 1. 같은 경로의 CSV 파일 자동 로드
DEFAULT_CSV_NAME = "llm_benchmark_comparison_2025_2026.csv"
csv_path = Path(__file__).resolve().parent / DEFAULT_CSV_NAME

@st.cache_data
def load_csv_from_path(path: Path) -> pd.DataFrame:
    try:
        return pd.read_csv(path, encoding="utf-8")
    except UnicodeDecodeError:
        return pd.read_csv(path, encoding="cp949")

@st.cache_data
def load_csv_from_upload(file) -> pd.DataFrame:
    if file.name.lower().endswith(".csv"):
        try:
            return pd.read_csv(file, encoding="utf-8")
        except UnicodeDecodeError:
            file.seek(0)
            return pd.read_csv(file, encoding="cp949")
    return pd.read_excel(file)

st.sidebar.header("📁 데이터 소스")
df = None
data_label = ""

if csv_path.exists():
    try:
        df = load_csv_from_path(csv_path)
        data_label = DEFAULT_CSV_NAME
        st.sidebar.success(f"자동 로드됨:\n`{DEFAULT_CSV_NAME}`")
    except Exception as e:
        st.sidebar.error(f"자동 로드 오류: {e}")

# 혹시 다른 파일을 올려보고 싶을 때를 위한 선택적 업로더
uploaded_file = st.sidebar.file_uploader(
    "다른 CSV/Excel 파일로 분석하려면 업로드하세요 (선택 사항)",
    type=["csv", "xlsx", "xls"]
)

if uploaded_file is not None:
    try:
        df = load_csv_from_upload(uploaded_file)
        data_label = uploaded_file.name
        st.sidebar.info(f"업로드 파일 사용 중:\n`{data_label}`")
    except Exception as e:
        st.error(f"업로드 파일을 읽는 중 오류가 발생했습니다: {e}")
        st.stop()

if df is None:
    st.warning(
        f"같은 경로에서 `{DEFAULT_CSV_NAME}` 파일을 찾지 못했습니다. "
        "GitHub 저장소에서 `.py` 파일과 같은 폴더에 CSV 파일이 있는지 확인하거나, 왼쪽 사이드바에서 직접 업로드해 주세요."
    )
    st.stop()

# 2. 사이드바 필터링
st.sidebar.header("🔍 모델 필터")
filtered_df = df.copy()

if "price_tier" in filtered_df.columns:
    tiers = filtered_df["price_tier"].dropna().unique().tolist()
    sel_tiers = st.sidebar.multiselect("가격 등급 (price_tier)", tiers, default=tiers)
    if sel_tiers:
        filtered_df = filtered_df[filtered_df["price_tier"].isin(sel_tiers)]

if "type" in filtered_df.columns:
    types = filtered_df["type"].dropna().unique().tolist()
    sel_types = st.sidebar.multiselect("모델 유형 (type)", types, default=types)
    if sel_types:
        filtered_df = filtered_df[filtered_df["type"].isin(sel_types)]

if "open_source" in filtered_df.columns:
    os_vals = filtered_df["open_source"].dropna().unique().tolist()
    sel_os = st.sidebar.multiselect("오픈소스 여부 (open_source)", os_vals, default=os_vals)
    if sel_os:
        filtered_df = filtered_df[filtered_df["open_source"].isin(sel_os)]

st.success(f"✅ **{data_label}** 로드 완료! ({filtered_df.shape[0]}개 모델 × {filtered_df.shape[1]}개 컬럼)")

# 3. 핵심 요약 지표 (KPI)
numeric_cols = filtered_df.select_dtypes(include=["number"]).columns.tolist()
kpi_cols = st.columns(4)
kpi_cols[0].metric("분석 모델 수", f"{len(filtered_df)}개")

if "overall_benchmark_avg" in filtered_df.columns and len(filtered_df) > 0:
    kpi_cols[1].metric("평균 종합 벤치마크", f"{filtered_df['overall_benchmark_avg'].mean():.2f}")
if "input_price_per_1m" in filtered_df.columns and len(filtered_df) > 0:
    kpi_cols[2].metric("평균 입력 단가 ($/1M)", f"${filtered_df['input_price_per_1m'].mean():.2f}")
if "speed_tok_s" in filtered_df.columns and len(filtered_df) > 0:
    kpi_cols[3].metric("평균 생성 속도 (tok/s)", f"{filtered_df['speed_tok_s'].mean():.1f}")

# 4. 데이터 표 및 분석 탭
st.header("1. 데이터 표 및 벤치마크 분석")
tab1, tab2, tab3, tab4 = st.tabs(["📋 데이터 표", "🏆 지표별 랭킹", "📈 기초 통계·결측치", "💡 데이터 인사이트"])

with tab1:
    keyword = st.text_input("모델명 또는 기관(organization) 검색:", "")
    view_df = filtered_df.copy()
    if keyword:
        mask = pd.Series(False, index=view_df.index)
        for col in ["model_name", "organization", "best_for"]:
            if col in view_df.columns:
                mask = mask | view_df[col].astype(str).str.contains(keyword, case=False, na=False)
        view_df = view_df[mask]
    st.dataframe(view_df, use_container_width=True, height=400)

with tab2:
    name_col = "model_name" if "model_name" in filtered_df.columns else filtered_df.columns[0]
    if numeric_cols:
        default_metric = numeric_cols.index("overall_benchmark_avg") if "overall_benchmark_avg" in numeric_cols else 0
        metric_col = st.selectbox("순위 기준 지표 선택:", numeric_cols, index=default_metric)
        top_k = st.slider("상위 표시 모델 수", 3, max(3, len(filtered_df)), min(10, len(filtered_df)))
        ranked = filtered_df[[name_col, metric_col]].sort_values(by=metric_col, ascending=False).head(top_k)
        st.dataframe(ranked, use_container_width=True)
        fig_rank = px.bar(
            ranked,
            x=metric_col,
            y=name_col,
            orientation="h",
            title=f"{metric_col} 상위 {top_k} 모델"
        )
        fig_rank.update_layout(yaxis={"categoryorder": "total ascending"})
        st.plotly_chart(fig_rank, use_container_width=True)

with tab3:
    st.subheader("수치형 컬럼 기초 통계")
    if numeric_cols:
        st.dataframe(filtered_df[numeric_cols].describe().T.round(2), use_container_width=True)
    st.subheader("결측치 및 고유값 현황")
    info_df = pd.DataFrame({
        "컬럼명": filtered_df.columns,
        "타입": filtered_df.dtypes.astype(str).values,
        "결측치 수": filtered_df.isnull().sum().values,
        "결측치(%)": (filtered_df.isnull().sum().values / max(len(filtered_df), 1) * 100).round(1),
        "고유값 수": filtered_df.nunique().values
    })
    st.dataframe(info_df, use_container_width=True)

with tab4:
    st.markdown(
        "- **가격과 성능의 관계**: 고가(Premium) 모델이 벤치마크 상위에 포진하는 경향이 있지만, 중저가(Mid-range/Budget) 모델 중에서도 종합 점수가 높은 가성비 모델이 있습니다.\n"
        "- **결측치(`parameters_b`) 해석**: 상용/비공개 모델은 파라미터 수를 공개하지 않아 결측치가 발생합니다. 결측치를 0으로 치환하면 평균이 왜곡되므로 분석 시 주의해야 합니다.\n"
        "- **탐구 포인트**: 코딩(`humaneval`, `swe_bench`), 일반 지식(`mmlu`), 과학/수학 추론(`gpqa_diamond`, `aime_2025`) 중 어떤 영역에서 격차가 큰지 비교해 보세요."
    )

# 5. 인터랙티브 차트 및 상관관계 히트맵
st.header("2. 차트 및 상관관계 분석")
all_cols = filtered_df.columns.tolist()
hover_cols = [c for c in ["model_name", "organization", "price_tier"] if c in all_cols]

c1, c2, c3 = st.columns(3)
with c1:
    x_default = all_cols.index("input_price_per_1m") if "input_price_per_1m" in all_cols else 0
    x_axis = st.selectbox("X축 선택", all_cols, index=x_default)
with c2:
    y_default = numeric_cols.index("overall_benchmark_avg") if "overall_benchmark_avg" in numeric_cols else 0
    y_axis = st.selectbox("Y축 선택", numeric_cols if numeric_cols else all_cols, index=y_default)
with c3:
    color_default = all_cols.index("price_tier") if "price_tier" in all_cols else 0
    color_axis = st.selectbox("색상 구분", ["없음"] + all_cols, index=color_default + 1 if "price_tier" in all_cols else 0)

fig_scatter = px.scatter(
    filtered_df,
    x=x_axis,
    y=y_axis,
    color=None if color_axis == "없음" else color_axis,
    hover_data=hover_cols,
    title=f"{x_axis} vs {y_axis}"
)
st.plotly_chart(fig_scatter, use_container_width=True)

if len(numeric_cols) >= 2:
    st.subheader("수치형 지표 상관계수 히트맵")
    default_corr = [
        c for c in [
            "input_price_per_1m", "output_price_per_1m",
            "mmlu", "humaneval", "swe_bench", "aime_2025",
            "speed_tok_s", "overall_benchmark_avg"
        ] if c in numeric_cols
    ]
    selected_corr = st.multiselect(
        "히트맵 대상 컬럼 선택",
        numeric_cols,
        default=default_corr if len(default_corr) >= 2 else numeric_cols[:8]
    )
    if len(selected_corr) >= 2:
        corr = filtered_df[selected_corr].corr()
        fig_hm = px.imshow(corr, text_auto=".2f", color_continuous_scale="RdBu_r", aspect="auto", title="상관계수 히트맵")
        st.plotly_chart(fig_hm, use_container_width=True)
