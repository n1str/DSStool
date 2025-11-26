"""Скрипт для чтения PDF документации REST API"""
import sys

try:
    import PyPDF2
    HAS_PYPDF2 = True
except ImportError:
    HAS_PYPDF2 = False

try:
    import pdfplumber
    HAS_PDFPLUMBER = True
except ImportError:
    HAS_PDFPLUMBER = False

def read_pdf_pypdf2(filename):
    """Читает PDF используя PyPDF2"""
    with open(filename, 'rb') as file:
        reader = PyPDF2.PdfReader(file)
        text = ""
        for page in reader.pages:
            text += page.extract_text() + "\n"
        return text

def read_pdf_pdfplumber(filename):
    """Читает PDF используя pdfplumber"""
    with pdfplumber.open(filename) as pdf:
        text = ""
        for page in pdf.pages:
            text += page.extract_text() + "\n"
        return text

if __name__ == "__main__":
    filename = "Public_REST_API_Developers_Guide.pdf"
    
    if HAS_PDFPLUMBER:
        print("Используется pdfplumber...")
        text = read_pdf_pdfplumber(filename)
    elif HAS_PYPDF2:
        print("Используется PyPDF2...")
        text = read_pdf_pypdf2(filename)
    else:
        print("Библиотеки для чтения PDF не установлены")
        sys.exit(1)
    
    # Сохраняем в файл для анализа
    with open("api_docs_extracted.txt", "w", encoding="utf-8") as f:
        f.write(text)
    
    print(f"Текст извлечен, сохранен в api_docs_extracted.txt")
    print(f"Длина текста: {len(text)} символов")
    print("\nПервые 2000 символов:")
    print(text[:2000])

