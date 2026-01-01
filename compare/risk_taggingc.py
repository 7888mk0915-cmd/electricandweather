import pandas as pd
import json
import pymysql
import math

# DB 연결
conn = pymysql.connect(
    host='localhost', user='root', password='tl737373',
    db='power_monitor', charset='utf8mb4'
)
print("✅ DB 연결 성공!")

# 데이터 불러오기
df = pd.read_sql("SELECT * FROM alerts_with_weather_fixed", conn)
conn.close()

# 전송값 파싱
def parse_json(js):
    try:
        val = json.loads(js)
        return pd.Series({
            '전압_c': val['v']['c'], '전압_m': val['v']['m'],
            '전류_c': val['c']['c'], '전류_m': val['c']['m']
        })
    except:
        return pd.Series({'전압_c': None, '전압_m': None, '전류_c': None, '전류_m': None})

df = pd.concat([df, df['전송값'].apply(parse_json)], axis=1)

# 수치 변환
for col in ['기온', '이슬점', '습도', '풍속', '측정값', '위도', '경도']:
    if col in df.columns:
        df[col] = pd.to_numeric(df[col], errors='coerce')

def is_alert(row):
    signal = str(row['이상신호'])
    try:
        value = float(row['측정값'])
    except:
        return False
    return ('누설전류' in signal and value >= 10) or (signal == '과전류' and value >= 20)

def safe_str(val):
    if val is None or (isinstance(val, float) and math.isnan(val)):
        return "정보 없음"
    return f"{val:.2f}" if isinstance(val, float) else str(val)

# 경보 판단
df['경보발생'] = df.apply(is_alert, axis=1)

# GeoJSON 생성
geo_df = df[['수신일자', '장치번호', '이상신호', '측정값', '경보발생', '위도', '경도']]
features = []
for _, row in geo_df.iterrows():
    try:
        lat = float(row['위도'])
        lon = float(row['경도'])
        features.append({
            "type": "Feature",
            "geometry": {"type": "Point", "coordinates": [lon, lat]},
            "properties": {
                "경보 일시": safe_str(row['수신일자']),
                "장치번호": safe_str(row['장치번호']),
                "이상신호": safe_str(row['이상신호']),
                "측정값": safe_str(row['측정값']),
                "경보발생": safe_str(row['경보발생'])
            }
        })
    except Exception as e:
        print(f"⚠️ 좌표 변환 실패: {e}")

geojson = {"type": "FeatureCollection", "features": features}

with open("basic_alerts.geojson", "w", encoding="utf-8") as f:
    json.dump(geojson, f, ensure_ascii=False, indent=2)

print("✅ basic_alerts.geojson 생성 완료")
