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
    "표, 기초 통계, 지표별 랭킹, 가격 대비 성능 산점도, 상관계수 히트맵과 **자동 데이터 분석 결과 및 최종 결론**을 함께 제공합니다."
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

if len(filtered_df) == 0:
    st.warning("선택한 필터 조건에 해당하는 모델이 없습니다. 필터를 조정해 주세요.")
    st.stop()

st.success(f"✅ **{data_label}** 로드 완료! ({filtered_df.shape[0]}개 모델 × {filtered_df.shape[1]}개 컬럼)")

# 3. 핵심 요약 지표 (KPI)
numeric_cols = filtered_df.select_dtypes(include=["number"]).columns.tolist()
kpi_cols = st.columns(4)
kpi_cols[0].metric("분석 모델 수", f"{len(filtered_df)}개")

if "overall_benchmark_avg" in filtered_df.columns:
    kpi_cols[1].metric("평균 종합 벤치마크", f"{filtered_df['overall_benchmark_avg'].mean():.2f}점")
if "input_price_per_1m" in filtered_df.columns:
    kpi_cols[2].metric("평균 입력 단가 ($/1M)", f"${filtered_df['input_price_per_1m'].mean():.2f}")
if "speed_tok_s" in filtered_df.columns:
    kpi_cols[3].metric("평균 생성 속도 (tok/s)", f"{filtered_df['speed_tok_s'].mean():.1f}")

# 4. 데이터 표 및 분석 탭
st.header("1. 데이터 표 및 벤치마크 분석")
tab1, tab2, tab3, tab4 = st.tabs([
    "📋 데이터 표",
    "🏆 지표별 랭킹",
    "📈 기초 통계·결측치",
    "💡 자동 분석 결과 & 인사이트"
])

name_col = "model_name" if "model_name" in filtered_df.columns else filtered_df.columns[0]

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
    st.subheader("📊 현재 필터 기준 자동 분석 요약")
    summary_lines = []

    if "overall_benchmark_avg" in filtered_df.columns:
        best_row = filtered_df.loc[filtered_df["overall_benchmark_avg"].idxmax()]
        worst_row = filtered_df.loc[filtered_df["overall_benchmark_avg"].idxmin()]
        avg_score = filtered_df["overall_benchmark_avg"].mean()
        summary_lines.append(
            f"- **종합 성능 1위**: `{best_row[name_col]}` (**{best_row['overall_benchmark_avg']:.2f}점**) / "
            f"최저: `{worst_row[name_col]}` (**{worst_row['overall_benchmark_avg']:.2f}점**) / "
            f"평균: **{avg_score:.2f}점**"
        )

    if "performance_per_dollar" in filtered_df.columns:
        ppd_row = filtered_df.loc[filtered_df["performance_per_dollar"].idxmax()]
        summary_lines.append(
            f"- **가성비(performance_per_dollar) 1위**: `{ppd_row[name_col]}` (**{ppd_row['performance_per_dollar']:,.2f}**)"
        )

    if "speed_tok_s" in filtered_df.columns:
        fast_row = filtered_df.loc[filtered_df["speed_tok_s"].idxmax()]
        summary_lines.append(
            f"- **가장 빠른 생성 속도**: `{fast_row[name_col]}` (**{fast_row['speed_tok_s']:.0f} tok/s**, 평균 {filtered_df['speed_tok_s'].mean():.1f} tok/s)"
        )

    if "swe_bench" in filtered_df.columns:
        swe_row = filtered_df.loc[filtered_df["swe_bench"].idxmax()]
        summary_lines.append(
            f"- **소프트웨어 엔지니어링 코딩(SWE-bench) 1위**: `{swe_row[name_col]}` (**{swe_row['swe_bench']:.1f}점**)"
        )

    if "humaneval" in filtered_df.columns:
        he_row = filtered_df.loc[filtered_df["humaneval"].idxmax()]
        summary_lines.append(
            f"- **코드 생성(HumanEval) 1위**: `{he_row[name_col]}` (**{he_row['humaneval']:.1f}점**)"
        )

    if summary_lines:
        st.markdown("\n".join(summary_lines))

    if "price_tier" in filtered_df.columns:
        target_cols = [c for c in ["input_price_per_1m", "output_price_per_1m", "overall_benchmark_avg", "performance_per_dollar", "speed_tok_s"] if c in filtered_df.columns]
        if target_cols:
            st.markdown("#### 💵 가격 등급(`price_tier`)별 평균 비교")
            tier_summary = filtered_df.groupby("price_tier")[target_cols].mean().round(2)
            tier_summary.insert(0, "모델 수", filtered_df.groupby("price_tier").size())
            st.dataframe(tier_summary, use_container_width=True)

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

# 6. 최종 결론 섹션 (독립 배치)
st.markdown("---")
st.header("3. 최종 결론")

conclusion_cols = st.columns(3)
with conclusion_cols[0]:
    if "overall_benchmark_avg" in filtered_df.columns:
        top_model = filtered_df.loc[filtered_df["overall_benchmark_avg"].idxmax()]
        st.metric("🏆 최고 종합 성능 모델", f"{top_model[name_col]}", f"{top_model['overall_benchmark_avg']:.2f}점")
with conclusion_cols[1]:
    if "performance_per_dollar" in filtered_df.columns:
        best_val = filtered_df.loc[filtered_df["performance_per_dollar"].idxmax()]
        st.metric("💰 최고 가성비 모델", f"{best_val[name_col]}", f"효율 {best_val['performance_per_dollar']:,.1f}")
with conclusion_cols[2]:
    if "speed_tok_s" in filtered_df.columns:
        fastest = filtered_df.loc[filtered_df["speed_tok_s"].idxmax()]
        st.metric("⚡ 최고 속도 모델", f"{fastest[name_col]}", f"{fastest['speed_tok_s']:.0f} tok/s")

st.success(
    "**종합 결론 요약**\n\n"
    "1. **비싼 모델이 항상 최선은 아닙니다**: 고가(Premium) 모델은 평균적으로 높은 벤치마크 점수를 기록하지만, "
    "중저가(Mid-range/Budget) 구간에도 성능 차이가 크지 않으면서 비용 효율(`performance_per_dollar`)이 훨씬 뛰어난 모델이 존재합니다.\n"
    "2. **결측치도 중요한 정보입니다**: 파라미터 수(`parameters_b`)가 비어 있는 모델은 대부분 상용·비공개 모델입니다. "
    "결측치를 0으로 채우지 않고 별도로 해석해야 통계가 왜곡되지 않습니다.\n"
    "3. **개발자 관점의 모델 선택 기준**: 일반 상식(`mmlu`)만 보기보다 실제 코딩·버그 수정 능력(`swe_bench`, `humaneval`), "
    "응답 속도(`speed_tok_s`), 입력 단가(`input_price_per_1m`)를 프로젝트 목적에 맞게 함께 비교하는 것이 효과적입니다."
)
