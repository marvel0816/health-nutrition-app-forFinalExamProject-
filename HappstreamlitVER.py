# app.py
# 필요한 패키지: streamlit, pandas, plotly
# 설치: pip install streamlit pandas plotly

import streamlit as st
import pandas as pd
import plotly.express as px
from io import StringIO
from datetime import datetime

import json
import os
import matplotlib.pyplot as plt
from matplotlib import rc

# 한글 폰트 (Windows 기준, 맑은 고딕)
rc('font', family='Malgun Gothic')
plt.rcParams['axes.unicode_minus'] = False  # 마이너스 깨짐 방지


st.set_page_config(page_title="맞춤 건강·식단 추천", layout="wide")

# -----------------------------
# 유틸 함수
# -----------------------------

BMI_LEVELS = [18.5, 25, 30]
def bmi_category(bmi: float) -> str:
    if bmi == 0:
        return "정보 부족"
    if bmi < BMI_LEVELS[0]:
        return "저체중"
    if bmi < BMI_LEVELS[1]:
        return "정상"
    if bmi < BMI_LEVELS[2]:
        return "과체중"
    return "비만"

# 기본 평균값 (모름 선택 시 사용하는 기준)
DEFAULT_SUGAR = 95      # mg/dL
DEFAULT_SYS_BP = 120    # mmHg (수축기)
DEFAULT_DIA_BP = 80     # mmHg (이완기)
DEFAULT_PULSE = 75      # bpm

def mifflin_st_jeor(sex: str, weight: float, height: float, age: int) -> float:
    """기초대사량(BMR) 계산"""
    if sex == "남성":
        return 10 * weight + 6.25 * height - 5 * age + 5
    else:
        return 10 * weight + 6.25 * height - 5 * age - 161

ACTIVITY_FACTORS = {
    "거의 운동 없음": 1.2,
    "가벼운 활동(주 1-3회)": 1.375,
    "보통 활동(주 3-5회)": 1.55,
    "활동적(주 6-7회)": 1.725,
    "매우 활동적(하루 2회)": 1.9,
}

def default_food_db() -> pd.DataFrame:
    data = [
        {"food": "현미밥", "unit": "1공기", "unit_g": 200, "kcal": 310, "carb": 66, "protein": 6, "fat": 2, "sodium": 5},
        {"food": "흰쌀밥", "unit": "1공기", "unit_g": 200, "kcal": 350, "carb": 78, "protein": 6, "fat": 0.5, "sodium": 2},
        {"food": "닭가슴살", "unit": "100g", "unit_g": 100, "kcal": 165, "carb": 0, "protein": 31, "fat": 3.6, "sodium": 70},
        {"food": "달걀", "unit": "1개(50g)", "unit_g": 50, "kcal": 78, "carb": 0.6, "protein": 6, "fat": 5, "sodium": 62},
        {"food": "사과", "unit": "1개(180g)", "unit_g": 180, "kcal": 95, "carb": 25, "protein": 0.5, "fat": 0.3, "sodium": 2},
        {"food": "두부", "unit": "반모(150g)", "unit_g": 150, "kcal": 120, "carb": 3, "protein": 13, "fat": 7, "sodium": 8},
        {"food": "우유", "unit": "1컵(200ml)", "unit_g": 200, "kcal": 130, "carb": 9.6, "protein": 6.6, "fat": 7.4, "sodium": 100},
        {"food": "요거트(플레인)", "unit": "1개(100g)", "unit_g": 100, "kcal": 61, "carb": 4.7, "protein": 3.5, "fat": 3.3, "sodium": 36},
        {"food": "고구마", "unit": "1개(150g)", "unit_g": 150, "kcal": 180, "carb": 41, "protein": 2.6, "fat": 0.2, "sodium": 72},
        {"food": "올리브오일", "unit": "1T(14g)", "unit_g": 14, "kcal": 119, "carb": 0, "protein": 0, "fat": 13.5, "sodium": 0},
    ]
    return pd.DataFrame(data)


def safe_div(a, b):
    try:
        return a / b if b else 0
    except Exception:
        return 0

#기록/그래프 관련 함수  
RECORD_PATH = "health_record.json"

def save_record(name, date_str, bmi, sys_bp, sugar):
    """이름/날짜 기준으로 건강 기록 저장 (있으면 덮어쓰기)"""
    record = {
        "name": name,
        "date": date_str,
        "bmi": float(bmi),
        "bp_sys": float(sys_bp),
        "sugar": float(sugar),
    }

    if os.path.exists(RECORD_PATH):
        try:
            with open(RECORD_PATH, "r", encoding="utf-8") as f:
                data = json.load(f)
        except json.JSONDecodeError:
            data = []
    else:
        data = []

    # 같은 날짜+이름 있으면 덮어쓰기
    updated = False
    for idx, entry in enumerate(data):
        if entry["date"] == record["date"] and entry["name"] == record["name"]:
            data[idx] = record
            updated = True
            break

    if not updated:
        data.append(record)

    with open(RECORD_PATH, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=4)


def load_records(name):
    """특정 이름의 모든 기록 불러오기"""
    if not os.path.exists(RECORD_PATH):
        return []
    with open(RECORD_PATH, "r", encoding="utf-8") as f:
        data = json.load(f)
    return [d for d in data if d["name"] == name]


def make_history_figure(records):
    """BMI/혈압/혈당 추이 그래프 matplotlib Figure로 생성"""
    # 날짜순 정렬
    records = sorted(records, key=lambda x: x["date"])

    dates = [r["date"] for r in records]
    bmi_list = [r["bmi"] for r in records]
    sys_list = [r["bp_sys"] for r in records]
    sugar_list = [r["sugar"] for r in records]

    fig, axes = plt.subplots(3, 1, figsize=(8, 10), sharex=True)

    # BMI
    axes[0].plot(dates, bmi_list, marker='o')
    axes[0].set_title("BMI 변화 추이")
    axes[0].set_ylabel("BMI")
    axes[0].grid(True)

    # 혈압
    axes[1].plot(dates, sys_list, marker='o', label="수축기")
    axes[1].set_title("혈압 변화 추이")
    axes[1].set_ylabel("mmHg")
    axes[1].legend()
    axes[1].grid(True)

    # 혈당
    axes[2].plot(dates, sugar_list, marker='o')
    axes[2].set_title("혈당 변화 추이")
    axes[2].set_ylabel("mg/dL")
    axes[2].set_xlabel("날짜")
    axes[2].grid(True)

    plt.tight_layout()
    return fig

# -----------------------------
# 사이드바: 목표 설정/불러오기
# -----------------------------
st.sidebar.title("데이터 & 목표 설정")

st.sidebar.subheader("사용자 기본정보 입력")
sex = st.sidebar.selectbox("성별", ["남성", "여성"], index=0)
age = st.sidebar.number_input("나이", 12, 100, value=20)
height = st.sidebar.number_input("키(cm)", 100, 250, value=170)
weight = st.sidebar.number_input("몸무게(kg)", 30, 200, value=70)
act = st.sidebar.selectbox("활동수준", list(ACTIVITY_FACTORS.keys()), index=2)

bmr = mifflin_st_jeor(sex, weight, height, age)
tdee = bmr * ACTIVITY_FACTORS[act]

st.sidebar.divider()

# -----------------------------
# 매크로 권장치(기본 가이드라인) 계산
# 단백질: 체중 * 1.6 g, 지방: 총열량의 25%, 탄수: 나머지
# -----------------------------
prot_auto = weight * 1.6
fat_kcal_auto = tdee * 0.25
fat_auto = fat_kcal_auto / 9
carb_kcal_auto = tdee - (prot_auto * 4 + fat_auto * 9)
carb_auto = max(carb_kcal_auto / 4, 0)

# 처음 실행 시 기본값 세팅
if "target_kcal" not in st.session_state:
    st.session_state["target_kcal"] = int(tdee)
    st.session_state["target_carb"] = int(carb_auto)
    st.session_state["target_pro"]  = int(prot_auto)
    st.session_state["target_fat"]  = int(fat_auto)
    st.session_state["target_na"]   = 2000

# 현재 정보로 목표 재계산 버튼
if st.sidebar.button("현재 정보로 목표 재계산"):
    st.session_state["target_kcal"] = int(tdee)
    st.session_state["target_carb"] = int(carb_auto)
    st.session_state["target_pro"]  = int(prot_auto)
    st.session_state["target_fat"]  = int(fat_auto)
    st.session_state["target_na"]   = 2000

# -----------------------------
# 사용자 수동 조정 가능 위젯
# (key 안 쓰고, value에 session_state 값 넣기)
# -----------------------------
st.sidebar.subheader("목표(수정 가능)")
target_kcal = st.sidebar.number_input(
    "열량(kcal)", value=st.session_state["target_kcal"], step=50
)
target_carb = st.sidebar.number_input(
    "탄수화물(g)", value=st.session_state["target_carb"], step=5
)
target_pro  = st.sidebar.number_input(
    "단백질(g)", value=st.session_state["target_pro"],  step=5
)
target_fat  = st.sidebar.number_input(
    "지방(g)", value=st.session_state["target_fat"],  step=5
)
target_na   = st.sidebar.number_input(
    "나트륨(mg)", value=st.session_state["target_na"], step=50
)

# 사용자가 수정한 값으로 다시 state 업데이트
st.session_state["target_kcal"] = target_kcal
st.session_state["target_carb"] = target_carb
st.session_state["target_pro"]  = target_pro
st.session_state["target_fat"]  = target_fat
st.session_state["target_na"]   = target_na

# 나중에 쓰기 위해 딕셔너리로 묶기
TARGETS = {
    "kcal": target_kcal,
    "carb": target_carb,
    "protein": target_pro,
    "fat": target_fat,
    "sodium": target_na,
}

with st.sidebar.expander("식품 DB 불러오기(CSV)", expanded=False):
    st.caption("컬럼 예시: food,unit,unit_g,kcal,carb,protein,fat,sodium")
    uploaded = st.file_uploader("foods.csv", type=["csv"])    

if uploaded:
    try:
        foods_df = pd.read_csv(uploaded)
    except Exception:
        foods_df = default_food_db()
        st.sidebar.error("CSV를 읽는 중 오류가 발생해 기본 DB를 사용합니다.")
else:
    foods_df = default_food_db()


# -----------------------------
# 메인: 헤더
# -----------------------------
st.title("맞춤 건강·식단 추천 앱 🩺🍎")
st.caption("사용자 상태를 분석해 식단과 운동을 제안합니다. ")
st.caption("※ 본 앱은 일반적인 참고용 예시이며, 의학적 진단을 대체하지 않습니다. 건강 이상이 우려될 경우 관련 전문가와 상담하시길 권장드립니다.")

# rerun 자체 버튼
if st.button("🔄 전체 다시 계산하기"):
    st.rerun()  # streamlit>=1.27
    # 구버전이면 st.experimental_rerun()

st.header("I. 사용자 세부 건강정보 입력")

# 한 줄에 4개: 혈압, 혈당, 맥박, 생활패턴
col1, col2, col3, col4 = st.columns(4)
with col1:
    bp = st.number_input("수축기 혈압(mmHg)", 80, 240, value=DEFAULT_SYS_BP)
with col2:
    sugar = st.number_input("공복 혈당(mg/dL)", 60, 400, value=DEFAULT_SUGAR)
with col3:
    pulse = st.number_input("맥박(bpm)", 40, 180, value=DEFAULT_PULSE)
with col4:
    lifestyle = st.selectbox("생활패턴", ["규칙적", "불규칙적"], index=0)

# 모름 체크 + 안내 문구 (질환/이력 위에 배치)
c5, c6, c7 = st.columns(3)
with c5:
    bp_unknown = st.checkbox("혈압 모름", value=False)
    st.caption("※ 모름 선택 시 평균값(120/80mmHg)으로 평가합니다.")
with c6:
    sugar_unknown = st.checkbox("혈당 모름", value=False)
    st.caption("※ 모름 선택 시 평균값(약 95mg/dL)으로 평가합니다.")
with c7:
    pulse_unknown = st.checkbox("맥박 모름", value=False)
    st.caption("※ 모름 선택 시 평균값(분당 75회)으로 평가합니다.")

# 기저질환 및 병력 
condition_options = ["없음", "모름", "당뇨", "고지혈증", "폐 질환", "알레르기", "면역력 저하"]

conditions = st.multiselect(
    "질환/이력(해당시 선택)",
    condition_options,
    default=["없음"],
)
# '없음'이랑 다른 질환이 같이 선택된 경우 정리
if "없음" in conditions and len(conditions) > 1:
    conditions = [c for c in conditions if c != "없음"]
    st.warning("'없음'과 다른 질환이 함께 선택되어, 분석에서는 '없음'을 제외하고 계산합니다.")

bmi = round(safe_div(weight, (height/100)**2), 1) if height else 0
st.metric("BMI", f"{bmi:.1f}", help="18.5~24.9가 일반적 정상 범위")
st.write(f"체중 상태: **{bmi_category(bmi)}**")

# 모름 선택 시 평균값으로 대체
effective_sugar = DEFAULT_SUGAR if sugar_unknown else sugar
effective_sys_bp = DEFAULT_SYS_BP if bp_unknown else bp
# 이완기 혈압은 따로 입력이 없으니 평균값만 사용(필요시 입력 추가 가능)
effective_dia_bp = DEFAULT_DIA_BP
effective_pulse = DEFAULT_PULSE if pulse_unknown else pulse

# -----------------------------
# II. 건강 상태 분석
# -----------------------------

st.header("II. 건강 상태 분석")
msgs = []

# BMI 관련
if bmi and bmi < 18.5:
    msgs.append("저체중: 에너지 섭취와 근력운동을 늘려주세요.")
elif bmi and bmi >= 25:
    msgs.append("과체중/비만: 열량 조절과 유산소 위주 운동이 필요합니다.")

# 모름 안내 메시지
if sugar_unknown:
    msgs.append("공복 혈당을 모름으로 선택하여 평균값(약 95mg/dL)을 기준으로 평가했습니다.")
if bp_unknown:
    msgs.append("혈압을 모름으로 선택하여 평균값(120/80mmHg)을 기준으로 평가했습니다.")
if pulse_unknown:
    msgs.append("맥박을 모름으로 선택하여 평균값(분당 75회)을 기준으로 평가했습니다.")

# 혈당/당뇨 관련
if effective_sugar >= 126 or ("당뇨" in conditions):
    msgs.append("혈당 관리 필요: 단순당/액상과당을 줄이고 식이섬유를 늘리세요.")
elif effective_sugar >= 100:
    msgs.append("공복혈당장애 가능성: 향후 당뇨병 위험이 증가할 수 있습니다.")

# 혈압 관련
if effective_sys_bp >= 140:
    msgs.append("고혈압 주의: 염분 섭취(나트륨)를 줄이세요.")

# 생활 패턴/면역 관련 (2번에서 설명할 조건과 같이 활용)
immune_risk = ("면역력 저하" in conditions) or (lifestyle == "불규칙적")
if immune_risk:
    msgs.append("면역 저하가 우려되어, 규칙적인 수면과 식사·스트레스 관리가 중요합니다.")

if not msgs:
    msgs.append("특이 위험 신호 없음. 균형 잡힌 식단과 규칙적 운동을 유지하세요.")

for m in msgs:
    st.info(m)

# -----------------------------
# III. 식단 입력 & 분석
# -----------------------------
st.header("III. 식단 분석 및 조언")

st.subheader("1) 음식 선택")
search = st.text_input("검색", "")
if search:
    options = foods_df[foods_df["food"].str.contains(search, case=False, na=False)]["food"].tolist()
else:
    options = foods_df["food"].tolist()
st.caption("※ 검색어를 입력한 뒤, 아래 음식 목록을 펼치면 해당 단어가 포함된 음식만 표시됩니다.")

selected = st.multiselect("음식을 선택하세요", options)

meal_rows = []
for food in selected:
    row = foods_df[foods_df["food"] == food].iloc[0].to_dict()
    qty = st.number_input(f"{food} 수량(인분)", min_value=0.0, value=1.0, step=0.5)
    row["qty"] = qty
    meal_rows.append(row)

meal_df = pd.DataFrame(meal_rows)

st.subheader("1-1) 직접 칼로리 입력")
custom_food_name = st.text_input("기타 음식 이름 (예: 과자, 야식 등)", "")
custom_food_kcal = st.number_input("기타 음식 열량(kcal)", min_value=0.0, value=0.0, step=10.0)

# 나중 합계 계산할 때 함께 반영
extra_kcal = custom_food_kcal if custom_food_name else 0.0

# 합계 계산
if meal_df.empty and extra_kcal == 0:
    totals = {"kcal": 0, "carb": 0, "protein": 0, "fat": 0, "sodium": 0}
else:
    totals = {
        "kcal": float((meal_df["kcal"] * meal_df["qty"]).sum()) + extra_kcal,
        "carb": float((meal_df["carb"] * meal_df["qty"]).sum()),
        "protein": float((meal_df["protein"] * meal_df["qty"]).sum()),
        "fat": float((meal_df["fat"] * meal_df["qty"]).sum()),
        "sodium": float((meal_df["sodium"] * meal_df["qty"]).sum()),
    }

c1, c2 = st.columns([1.4, 1])
with c1:
    if not meal_df.empty:
        view = meal_df[["food", "unit", "qty", "kcal", "carb", "protein", "fat", "sodium"]].copy()
        view.rename(columns={"qty": "인분"}, inplace=True)
        view["총kcal"] = view["kcal"] * view["인분"]
        view["총탄수(g)"] = view["carb"] * view["인분"]
        view["총단백(g)"] = view["protein"] * view["인분"]
        view["총지방(g)"] = view["fat"] * view["인분"]
        view["총Na(mg)"] = view["sodium"] * view["인분"]
        st.dataframe(view, use_container_width=True)
    elif extra_kcal > 0:
        st.info("선택된 음식은 없지만, 직접 입력한 열량은 합계에 반영되었습니다.")
    else:
        st.info("음식을 선택해 주세요.")

with c2:
    st.metric("총 열량(kcal)", f"{totals['kcal']:.0f}")
    st.metric("탄수화물(g)", f"{totals['carb']:.1f}")
    st.metric("단백질(g)", f"{totals['protein']:.1f}")
    st.metric("지방(g)", f"{totals['fat']:.1f}")
    st.metric("나트륨(mg)", f"{totals['sodium']:.0f}")

st.subheader("2) 목표 대비 차트")
comp_df = pd.DataFrame({
    "영양소": ["kcal", "carb", "protein", "fat", "sodium"],
    "섭취값": [totals["kcal"], totals["carb"], totals["protein"], totals["fat"], totals["sodium"]],
    "목표값": [TARGETS["kcal"], TARGETS["carb"], TARGETS["protein"], TARGETS["fat"], TARGETS["sodium"]],
})

melted = comp_df.melt(id_vars="영양소", value_vars=["섭취값", "목표값"], var_name="구분", value_name="값")
fig = px.bar(melted, x="영양소", y="값", color="구분", barmode="group", height=380)
st.plotly_chart(fig, use_container_width=True)

st.subheader("3) 자동 분류(보충/주의)")
ratios = {
    "탄수화물": safe_div(totals["carb"], TARGETS["carb"]),
    "단백질": safe_div(totals["protein"], TARGETS["protein"]),
    "지방": safe_div(totals["fat"], TARGETS["fat"]),
    "나트륨": safe_div(totals["sodium"], TARGETS["sodium"]),
}
need = [k for k, r in ratios.items() if r < 0.7]
over = [k for k, r in ratios.items() if r > 1.2]

if need:
    st.warning("보충 권장: " + ", ".join(need))
if over:
    st.error("주의(과잉): " + ", ".join(over))
if not need and not over:
    st.success("균형이 비교적 좋아요 👏")

# -----------------------------
# IV. 운동 추천
# -----------------------------

st.header("IV. 운동 추천")
rec_msgs = []

# 기본 체중 기준
if bmi >= 25:
    rec_msgs.append("유산소 중심: 빠른 걷기·자전거·수영 30~60분, 주 4~6회")
    rec_msgs.append("근력: 하체 위주 20~30분, 주 2~3회")
elif bmi < 18.5:
    rec_msgs.append("근력 중심: 전신 30분, 주 3~4회 + 충분한 에너지/단백질")
else:
    rec_msgs.append("유지 목적: 가벼운 조깅·인터벌·전신 스트레칭 주 3~5회")

# 혈압/당뇨
if ("고혈압" in conditions) or effective_sys_bp >= 140:
    rec_msgs.append("고혈압 주의: 최대근력 고강도는 피하고, 유산소 위주로 진행하세요.")
if ("당뇨" in conditions) or effective_sugar >= 126:
    rec_msgs.append("당뇨 주의: 식후 1시간 내 15~30분 걷기/자전거를 권장합니다.")

# 폐 질환
if "폐 질환" in conditions:
    rec_msgs.append("폐 질환이 있어 숨이 많이 차는 격렬한 운동보다는, 무리가 덜한 걷기·가벼운 자전거부터 시작하세요.")
    rec_msgs.append("호흡곤란·흉통이 느껴지면 즉시 운동을 중단하고 의료진과 상담하는 것이 안전합니다.")

# 면역력 저하/불규칙 생활
if immune_risk:
    rec_msgs.append("면역력 관리: 과한 운동보다는 규칙적인 가벼운 운동과 충분한 수면이 중요합니다.")

for m in rec_msgs:
    st.write("- " + m)

# -----------------------------
# V. 요약 리포트 생성 & 다운로드
# -----------------------------
st.header("V. 요약 리포트")

report_lines = []
report_lines.append(f"생성 일시: {datetime.now().strftime('%Y-%m-%d %H:%M')}")
report_lines.append("\n[개인 정보]")
report_lines.append(f"성별/나이: {sex}/{age}")
report_lines.append(f"키/몸무게: {height} cm / {weight} kg (BMI {bmi:.1f}, {bmi_category(bmi)})")
report_lines.append(f"활동수준: {act}  | 추정 TDEE: {int(tdee)} kcal")

report_lines.append("\n[건강 분석]")
for m in msgs:
    report_lines.append("- " + m)

# 알레르기/면역 관련 추가 설명
if "알레르기" in conditions:
    report_lines.append("- 알레르기가 있어 새로운 식재료 섭취 시 성분표를 반드시 확인해야 합니다.")
if immune_risk:
    report_lines.append("- 면역력 저하가 우려되어 규칙적인 수면·식사, 균형 잡힌 영양 섭취가 중요합니다.")

report_lines.append("\n[식단 요약]")
report_lines.append(f"총열량: {totals['kcal']:.0f} kcal | 탄:{totals['carb']:.1f}g 단:{totals['protein']:.1f}g 지:{totals['fat']:.1f}g Na:{totals['sodium']:.0f}mg")
if need:
    report_lines.append("보충 권장: " + ", ".join(need))
if over:
    report_lines.append("주의(과잉): " + ", ".join(over))

report_lines.append("\n[운동 추천]")
for m in rec_msgs:
    report_lines.append("- " + m)

report_lines.append("\n※ 본 앱은 일반적인 참고용이며, 의학적 진단을 대체하지 않습니다. "
                    "건강 이상이 우려될 경우 관련 전문가와 상담하시길 권장드립니다.")

report_text = "\n".join(report_lines)

st.subheader("리포트 미리보기")
st.markdown(f"```text\n{report_text}\n```")

st.download_button(
    label="리포트 .txt 다운로드",
    data=report_text.encode("utf-8-sig"),
    file_name="health_nutrition_report.txt",
    mime="text/plain",
)

st.caption("※ 본 앱은 일반적인 참고용이며, 의학적 진단을 대체하지 않습니다. 건강 이상이 우려될 경우 관련 전문가와 상담하시길 권장드립니다.")

# -----------------------------
# VI. 건강 기록 & 추이 그래프
# -----------------------------
st.header("VI. 건강 기록 & 추이 그래프")

col_name, col_date = st.columns(2)
with col_name:
    name_for_record = st.text_input("기록용 이름", "")
with col_date:
    date_for_record = st.date_input("기록 날짜", datetime.now().date())

date_str = date_for_record.strftime("%Y-%m-%d")

col_save, col_graph = st.columns(2)

with col_save:
    if st.button("오늘 기록 저장"):
        if not name_for_record:
            st.warning("이름을 입력해야 기록을 저장할 수 있습니다.")
        else:
            save_record(
                name=name_for_record,
                date_str=date_str,
                bmi=bmi,
                sys_bp=effective_sys_bp,
                sugar=effective_sugar,
            )
            st.success(f"{name_for_record} 님의 {date_str} 기록이 저장되었습니다.")

with col_graph:
    if st.button("해당 이름의 추이 그래프 보기"):
        if not name_for_record:
            st.warning("이름을 입력해야 그래프를 볼 수 있습니다.")
        else:
            records = load_records(name_for_record)
            if len(records) < 2:
                st.warning("그래프를 그리려면 최소 2일 이상의 기록이 필요합니다.")
            else:
                fig = make_history_figure(records)
                st.pyplot(fig)

st.caption("※ 본 앱은 일반적인 참고용이며, 의학적 진단을 대체하지 않습니다. 건강 이상이 우려될 경우 관련 전문가와 상담하시길 권장드립니다.")