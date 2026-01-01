import pandas as pd
import pymysql

# 엑셀 정제 데이터 불러오기
excel_df = pd.read_excel("C:/Users/wken7/OneDrive/바탕 화면/캡스톤자료/캡스톤/공사설비정보.xlsx")
excel_df = excel_df[['장치번호', '좌표(Y)', '좌표(X)']].rename(columns={
    '좌표(Y)': '위도',
    '좌표(X)': '경도'
})

# MySQL 연결
conn = pymysql.connect(
    host='localhost',
    user='root',
    password='tl737373',
    db='power_monitor',
    charset='utf8mb4'
)
cursor = conn.cursor()

# UPDATE 쿼리 실행 (alerts_with_weather_fixed 기준)
updated = 0
for _, row in excel_df.iterrows():
    lat, lon, device = row['위도'], row['경도'], row['장치번호']
    if pd.notnull(lat) and pd.notnull(lon):
        cursor.execute("""
            UPDATE alerts_with_weather_fixed
            SET 위도 = %s, 경도 = %s
            WHERE 장치번호 = %s
        """, (lat, lon, device))
        updated += cursor.rowcount

conn.commit()
cursor.close()
conn.close()
print(f"✅ {updated}건 좌표가 alerts_with_weather_fixed 테이블에 업데이트 완료되었습니다.")

