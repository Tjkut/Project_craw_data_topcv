import pandas as pd
import os
import re

# ============================================
# SETUP PATH
# ============================================
current_dir = os.path.dirname(os.path.abspath(__file__))
print(f"[INFO] Current directory: {current_dir}")

data_path = os.path.join(current_dir, "..", "data-files", "topcv_data_analyst_jobs.csv")
clean_data_path = os.path.join(current_dir, "..", "data-files", "topcv_clean_data.csv")

print(f"[INFO] Input file: {data_path}")
print(f"[INFO] Output file: {clean_data_path}")

# ============================================
# LOAD DATA
# ============================================
df_datatopcv = pd.read_csv(data_path)
print(f"\n[INFO] Original shape: {df_datatopcv.shape}")

# ============================================
# PHẦN 0: XÓA CỘT TRỐNG VÀ TRÙNG LẶP
# ============================================

print("\n[INFO] Dropping columns...")

# 1. Xóa cột trống 100%
empty_cols = ['company_website', 'company_size', 'company_industry', 
              'company_address', 'company_description']
df_datatopcv = df_datatopcv.drop(columns=empty_cols, errors='ignore')
print(f"  • Dropped empty columns: {empty_cols}")

# 2. Xóa cột trùng lặp
redundant_cols = ['detail_title', 'detail_salary', 'detail_location', 
                  'detail_experience', 'company_url_from_job']
df_datatopcv = df_datatopcv.drop(columns=redundant_cols, errors='ignore')
print(f"  • Dropped redundant columns: {redundant_cols}")

print(f"[INFO] After dropping: {df_datatopcv.shape}")

# ============================================
# PHẦN 1: XỬ LÝ LƯƠNG (SALARY)
# ============================================

print("\n[INFO] Processing salary...")

def extract_salary_values(salary_text):
    """
    Extract min and max salary from text
    Examples:
    - "15 - 25 triệu" → (15.0, 25.0)
    - "20 triệu" → (20.0, None)
    - "Tới 30 triệu" → (None, 30.0)
    - "Thỏa thuận" → (None, None)
    """
    text = str(salary_text).lower().strip()
    
    # Handle "Thỏa thuận" or empty
    if 'thỏa thuận' in text or 'thoả thuận' in text or text == 'nan' or text == '':
        return None, None
    
    # Remove thousand separators (15.000.000 -> 15000000)
    text = text.replace('.', '')
    
    # Extract all numbers
    numbers = re.findall(r'\d+', text)
    numbers = [float(n) for n in numbers]
    
    if len(numbers) >= 2:
        # Example: "10 - 20 triệu" -> min=10.0, max=20.0
        return numbers[0], numbers[1]
    elif len(numbers) == 1:
        # Check if it's a maximum (tới, đến, lên đến)
        if any(keyword in text for keyword in ['tới', 'đến', 'upto', 'lên đến', 'up to']):
            return None, numbers[0]
        else:
            return numbers[0], None
            
    return None, None

# Apply function to create salary_min and salary_max
df_datatopcv[['salary_min', 'salary_max']] = df_datatopcv['salary_list'].apply(
    lambda x: pd.Series(extract_salary_values(x))
)

# Calculate average salary
df_datatopcv['salary_avg'] = (df_datatopcv['salary_min'] + df_datatopcv['salary_max']) / 2

print(f"[SUCCESS] Salary parsing completed")
print(f"\n--- TOP 10 SALARY RESULTS ---")
print(df_datatopcv[['salary_list', 'salary_min', 'salary_max', 'salary_avg']].head(10))

# ============================================
# PHẦN 2: XỬ LÝ KINH NGHIỆM (EXPERIENCE)
# ============================================

print("\n[INFO] Processing experience...")

def extract_experience(exp_text):
    """
    Extract experience years from text
    Examples:
    - "Không yêu cầu" → 0.0
    - "Dưới 1 năm" → 0.5
    - "1 năm" → 1.0
    - "3 - 5 năm" → 3.0 (lấy số đầu tiên)
    """
    text = str(exp_text).lower().strip()
    
    # No experience required
    if 'không yêu cầu' in text or 'chưa có' in text or 'fresh' in text:
        return 0.0
        
    # Less than 1 year
    if 'dưới 1 năm' in text:
        return 0.5
        
    # Extract first number (VD: "1 năm", "3 - 5 năm" -> 3.0)
    match = re.search(r'\d+', text)
    if match:
        return float(match.group())
        
    return None

# Apply function to create exp_years
df_datatopcv['exp_years'] = df_datatopcv['exp_list'].apply(extract_experience)

print(f"[SUCCESS] Experience parsing completed")
print(f"\n--- TOP 10 EXPERIENCE RESULTS ---")
print(df_datatopcv[['exp_list', 'exp_years']].head(10))

# ============================================
# PHẦN 3: XỬ LÝ NGÀY THÁNG (DEADLINE)
# ============================================

print("\n[INFO] Processing deadline...")

# Convert deadline from string to datetime format (YYYY-MM-DD)
df_datatopcv['deadline'] = pd.to_datetime(df_datatopcv['deadline'], format='%d/%m/%Y', errors='coerce')

print(f"[SUCCESS] Deadline parsing completed")

# ============================================
# PHẦN 4: NORMALIZE LOCATION
# ============================================

print("\n[INFO] Normalizing location...")

LOCATION_MAP = {
    'hà nội': 'Hà Nội',
    'hồ chí minh': 'TP.HCM',
    'tp.hcm': 'TP.HCM',
    'tphcm': 'TP.HCM',
    'đà nẵng': 'Đà Nẵng',
    'cần thơ': 'Cần Thơ',
    'hải phòng': 'Hải Phòng',
}

def normalize_location(loc_text):
    """Normalize location name"""
    if not loc_text or str(loc_text) == 'nan':
        return None
    
    text = str(loc_text).lower().strip()
    # Remove "(mới)" or "(cũ)"
    text = re.sub(r'\s*\([^)]*\)\s*', '', text)
    
    for key, value in LOCATION_MAP.items():
        if key in text:
            return value
    
    return str(loc_text).strip().title()

df_datatopcv['location'] = df_datatopcv['address_list'].apply(normalize_location)

print(f"[SUCCESS] Location normalization completed")

# ============================================
# PHẦN 5: REMOVE DUPLICATES
# ============================================

print("\n[INFO] Removing duplicates...")
before_dedup = len(df_datatopcv)
df_datatopcv = df_datatopcv.drop_duplicates(subset=['job_url'], keep='first')
after_dedup = len(df_datatopcv)
print(f"[SUCCESS] Removed {before_dedup - after_dedup} duplicate rows")

# ============================================
# PHẦN 6: SELECT FINAL COLUMNS & FILL NaN
# ============================================

print("\n[INFO] Selecting final columns...")

final_columns = [
    'title',
    'company',
    'location',
    'job_url',
    'company_url',
    'salary_min',
    'salary_max',
    'salary_avg',
    'exp_years',
    'deadline',
    'tags',
    'working_addresses',
    'working_times',
    'desc_mota',
    'desc_yeucau',
    'desc_quyenloi',
]

df_final = df_datatopcv[final_columns].copy()

# Fill NaN in text columns
text_cols = ['tags', 'working_addresses', 'working_times', 'desc_mota', 'desc_yeucau', 'desc_quyenloi']
df_final.loc[:, text_cols] = df_final.loc[:, text_cols].fillna("Đang cập nhật")

print(f"[SUCCESS] Final shape: {df_final.shape}")

# ============================================
# PHẦN 7: STATISTICS
# ============================================

print("\n" + "="*60)
print("📊 DATA STATISTICS")
print("="*60)

print(f"\n✅ Total jobs: {len(df_final)}")
print(f"✅ Total companies: {df_final['company'].nunique()}")

print(f"\n📍 Top 10 locations:")
for loc, count in df_final['location'].value_counts().head(10).items():
    print(f"  • {loc}: {count}")

print(f"\n💰 Salary statistics (in millions VND):")
print(f"  • Salary Min - Mean: {df_final['salary_min'].mean():.1f}M, Median: {df_final['salary_min'].median():.1f}M")
print(f"  • Salary Max - Mean: {df_final['salary_max'].mean():.1f}M, Median: {df_final['salary_max'].median():.1f}M")
print(f"  • Salary Avg - Mean: {df_final['salary_avg'].mean():.1f}M, Median: {df_final['salary_avg'].median():.1f}M")

print(f"\n👥 Top 10 companies:")
for comp, count in df_final['company'].value_counts().head(10).items():
    print(f"  • {comp}: {count}")

print(f"\n📚 Experience requirements:")
for exp, count in df_final['exp_years'].value_counts().sort_index().items():
    if exp == 0.0:
        exp_text = "Không yêu cầu"
    elif exp == 0.5:
        exp_text = "Dưới 1 năm"
    else:
        exp_text = f"{int(exp)} năm"
    print(f"  • {exp_text}: {count}")

print("\n" + "="*60)

# ============================================
# PHẦN 8: SAVE CLEAN DATA
# ============================================

print(f"\n[INFO] Saving clean data...")

# Save CSV
df_final.to_csv(clean_data_path, index=False, encoding='utf-8-sig')
print(f"✅ CSV saved: {clean_data_path}")

# Save Excel
excel_path = clean_data_path.replace('.csv', '.xlsx')
df_final.to_excel(excel_path, index=False)
print(f"✅ Excel saved: {excel_path}")

print(f"\n🎉 DATA TRANSFORMATION COMPLETED! 🎉")
print(f"📊 Final shape: {df_final.shape[0]} rows × {df_final.shape[1]} columns")
print(f"✨ Data is ready for analysis or database upload!")