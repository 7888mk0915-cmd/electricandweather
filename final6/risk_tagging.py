import pandas as pd
import json
import pymysql
import math

# MySQL 연결
conn = pymysql.connect(
    host='localhost',
    user='root',
    password='tl737373',
    db='power_monitor',
    charset='utf8mb4'
)
print("✅ DB 연결 성공!")

# 데이터 불러오기 (정제된 테이블 사용)
df = pd.read_sql("SELECT * FROM alerts_with_weather_fixed", conn)
conn.close()

# 전송값 파싱 (전류/전압)
def parse_json(js):
    try:
        val = json.loads(js)
        return pd.Series({
            '전압_c': val['v']['c'],
            '전압_m': val['v']['m'],
            '전류_c': val['c']['c'],
            '전류_m': val['c']['m']
        })
    except:
        return pd.Series({'전압_c': None, '전압_m': None, '전류_c': None, '전류_m': None})

df = pd.concat([df, df['전송값'].apply(parse_json)], axis=1)

# 날짜 및 계절 처리
df['수신일자'] = pd.to_datetime(df['수신일자'])
df['month'] = df['수신일자'].dt.month

def get_season(month):
    if month in [12, 1, 2]: return '겨울'
    elif month in [3, 4, 5]: return '봄'
    elif month in [6, 7, 8]: return '여름'
    else: return '가을'

df['season'] = df['month'].apply(get_season)

cols_to_float = ['기온', '이슬점', '습도', '풍속', '측정값', '위도', '경도']
for col in cols_to_float:
    df[col] = pd.to_numeric(df[col], errors='coerce')

# 기준값 정의 (계절별 위험 요소 판단 기준)
season_rules = {
    '겨울': {'기온': 3.5, '이슬점': 0.0, '습도': 75},
    '봄':   {'기온': 18.0, '이슬점': 13.0, '습도': 78},
    '여름': {'기온': 26.0, '이슬점': 23.0, '습도': 85},
    '가을': {'풍속': 2.5, '이슬점': 1.5, '습도': 73}
}


def check_risk(row):
    season = row.get('season')
    rule = season_rules.get(season, {})
    risk = []

    if season == '겨울':
        if row['기온'] <= rule.get('기온', float('inf')):
            risk.append('기온↓')
        if row['이슬점'] <= rule.get('이슬점', float('inf')):  # ❗️반대 조건
            risk.append('이슬점↓')
        if row['습도'] >= rule.get('습도', -float('inf')):
            risk.append('습도↑')

    elif season == '봄':
        if row['기온'] <= rule.get('기온', float('inf')):
            risk.append('기온↓')
        if row['이슬점'] >= rule.get('이슬점', -float('inf')):
            risk.append('이슬점↑')
        if row['습도'] >= rule.get('습도', -float('inf')):
            risk.append('습도↑')

    elif season == '여름':
        if row['기온'] <= rule.get('기온', float('inf')):
            risk.append('기온↓')
        if row['이슬점'] >= rule.get('이슬점', -float('inf')):
            risk.append('이슬점↑')
        if row['습도'] >= rule.get('습도', -float('inf')):
            risk.append('습도↑')

    elif season == '가을':
        if row['풍속'] >= rule.get('풍속', -float('inf')):
            risk.append('풍속↑')
        if row['이슬점'] >= rule.get('이슬점', -float('inf')):
            risk.append('이슬점↑')
        if row['습도'] >= rule.get('습도', -float('inf')):
            risk.append('습도↑')

    return ', '.join(risk) if risk else '정상'


def is_alert(row):
    signal = str(row['이상신호'])
    try:
        value = float(row['측정값'])
    except:
        return False

    return (
        ('누설전류' in signal and value >= 10)
        or (signal == '과전류' and value >= 20)
    )

# 적용
df['위험요소'] = df.apply(check_risk, axis=1)
df['경보발생'] = df.apply(is_alert, axis=1)

def safe_str(val):
    if val is None or (isinstance(val, float) and math.isnan(val)):
        return "정보 없음"
    # 수치일 경우 소수 2자리로 표시
    if isinstance(val, float):
        return f"{val:.2f}"
    return str(val)


# GeoJSON 변환
geo_df = df[['수신일자', '장치번호', '이상신호', '측정값', '위험요소', '경보발생', '위도', '경도','기온', '풍속', '습도', '이슬점']]
features = []
# 📊 위도/경도 결측값 확인용 출력
print("\n📊 위도/경도 결측값 개수:")
print(df[['위도', '경도']].isnull().sum())

print("\n🧪 위도/경도 상위 5개 미리보기:")
print(df[['위도', '경도']].head())


for _, row in geo_df.iterrows():
    try:
        lat = float(str(row['위도']).strip())
        lon = float(str(row['경도']).strip())
        features.append({
            "type": "Feature",
            "geometry": {
                "type": "Point",
                "coordinates": [lon, lat]
            },
            "properties": {
                "경보 일시": safe_str(row['수신일자']),
                "장치번호": safe_str(row['장치번호']),
                "이상신호": safe_str(row['이상신호']),
                "측정값": safe_str(row['측정값']),
                "위험요소": safe_str(row['위험요소']),
                "경보발생": safe_str(row['경보발생']),
                "이슬점": safe_str(row.get('이슬점', '')),
                "습도": safe_str(row.get('습도', '')),
                "기온": safe_str(row.get('기온', '')),
                "풍속": safe_str(row.get('풍속속', '')),
            }
        })
    except Exception as e:
        print(f"⚠️ 좌표 변환 실패 → 위도: {row['위도']}, 경도: {row['경도']} | 에러: {e}")
        continue

    
geojson = {
    "type": "FeatureCollection",
    "features": features
}

with open("electric_alerts_with_coords.geojson", "w", encoding="utf-8") as f:
    json.dump(geojson, f, ensure_ascii=False, indent=2)

print("✅ electric_alerts_with_coords.geojson 생성 완료")
