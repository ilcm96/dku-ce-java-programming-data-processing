import json
import os

from dotenv import load_dotenv
from langchain_community.document_loaders import PyMuPDFLoader, Docx2txtLoader
from langchain_google_genai import (
    ChatGoogleGenerativeAI,
    HarmCategory,
    HarmBlockThreshold,
)
from langchain_teddynote.document_loaders import HWPLoader
from pydantic import BaseModel, Field

from prompt import STRUCTURALIZE_TEMPLATE


class ExchangeStudentReport(BaseModel):
    """교환학생 경험 보고서의 구조화된 정보."""

    school_name: str = Field(description="파견된 자매대학의 학교명")
    semester: str = Field(
        description="파견 연도와 학기 (예: '2022-1', '[2022-1, 2022-2]')"
    )
    country: str = Field(description="파견 국가명 (예: US, CA, KR, UK, DE)")
    application_preparation: str = Field(
        description="교환학생 지원 동기, 사전 정보 탐색, 공인 어학 시험 준비 방법, 서류 준비, 면접 준비 방법 및 후기 요약"
    )
    pre_departure_prep: str = Field(
        description="자매대학 지원서 제출, 합격 후 서류 준비, 비자 신청/발급 절차, 항공권/보험 준비, 숙소 신청, 준비물 체크리스트 및 패킹 관련 내용 요약"
    )
    arrival_settling_in: str = Field(
        description="공항 도착 후 이동, 숙소 입실, 오리엔테이션, 버디 매칭, 은행 계좌 개설, 유심/통신사 개통, 학생증 발급 등 초기 정착 과정 요약"
    )
    academics_campus_life: str = Field(
        description="학사 일정, 수강 신청/변경, 수업 방식/내용/수준, 교재, 학교 시설 이용, 자매대학 행사 참여 등 학업 및 캠퍼스 생활 요약"
    )
    accommodation_meals: str = Field(
        description="숙소 위치/환경/내부 시설/보안, 식사 해결 방법, 숙소 인근 편의시설 정보 요약"
    )
    other_useful_info: str = Field(
        description="현지 물가/생활비, 교통, 여행 정보, 유용한 웹사이트/앱, 생활 팁, 비상 연락망 등 기타 유용한 정보 요약"
    )
    overall_impressions: str = Field(
        description="프로그램 통해 얻은 것, 좋았던 점, 아쉬웠던 점, 후배들에게 전하고 싶은 말, 전반적인 소감 요약"
    )


def load_document_content(file_path):
    """
    주어진 파일의 확장자에 따라 적절한 로더를 사용하여 문서 내용을 로드합니다.
    """
    if file_path.endswith(".pdf"):
        loader = PyMuPDFLoader(file_path)
    elif file_path.endswith(".docx"):
        loader = Docx2txtLoader(file_path)
    elif file_path.endswith(".hwp"):
        loader = HWPLoader(file_path)
    elif file_path.endswith(".txt"):
        with open(file_path, "r", encoding="utf-8") as f:
            return f.read()
    else:
        raise ValueError(f"Unsupported file type: {file_path}")

    docs = loader.load()
    return "\n".join(doc.page_content for doc in docs if doc.page_content)


def extract_article_id(filename):
    """
    파일 이름에서 article ID를 추출합니다.
    """
    if filename.endswith(".txt"):
        return filename.split(".txt")[0].strip()
    elif "__" in filename:
        return filename.split("__")[0].strip()
    else:
        raise ValueError(f"Unsupported file name: {filename}")


def init_llm(gemini_model, api_key):
    """
    LLM 인스턴스를 초기화합니다.
    """
    llm = ChatGoogleGenerativeAI(
        model=gemini_model,
        api_key=api_key,
        temperature=0.1,
        safety_settings={
            HarmCategory.HARM_CATEGORY_SEXUALLY_EXPLICIT: HarmBlockThreshold.BLOCK_NONE,
            HarmCategory.HARM_CATEGORY_HATE_SPEECH: HarmBlockThreshold.BLOCK_NONE,
            HarmCategory.HARM_CATEGORY_HARASSMENT: HarmBlockThreshold.BLOCK_NONE,
            HarmCategory.HARM_CATEGORY_DANGEROUS_CONTENT: HarmBlockThreshold.BLOCK_NONE,
        },
    )
    return llm.with_structured_output(ExchangeStudentReport)


def structuralize_report(file_path, llm):
    """
    주어진 파일을 구조화된 보고서로 변환합니다.
    """
    content = load_document_content(file_path)
    if not content:
        raise ValueError(f"Failed to load content from {file_path}")

    prompt = STRUCTURALIZE_TEMPLATE.format(article=content)
    response = llm.invoke(prompt)
    return response.model_dump_json(indent=2)


def generate_structured_reports(data_dir: str, llm) -> list[dict]:
    """
    data_dir 에 있는 모든 파일을 읽어 구조화된 dict 리스트를 반환합니다.
    """
    reports = []
    for filename in os.listdir(data_dir):
        file_path = os.path.join(data_dir, filename)
        article_id = extract_article_id(filename)
        structured_json = structuralize_report(file_path, llm)
        data = {
            "article_id": article_id,
            **json.loads(structured_json),
        }
        reports.append(data)
    return reports


def save_structured_reports(reports: list[dict], output_dir: str) -> None:
    """
    구조화된 report dict 리스트를 output_dir 에 JSON 파일로 저장합니다.
    """
    os.makedirs(output_dir, exist_ok=True)
    for report in reports:
        report_id = report["article_id"]
        out_path = os.path.join(output_dir, f"{report_id}.json")
        with open(out_path, "w", encoding="utf-8") as f:
            json.dump(report, f, ensure_ascii=False, indent=2)
            f.write("\n")
        print(f"Saved structured report for article ID: {report_id}")


def main():
    # 1. 환경변수 설정
    load_dotenv()
    gemini_model = os.getenv("GEMINI_MODEL")
    api_key = os.getenv("API_KEY")

    # 2. LLM 인스턴스 생성
    llm = init_llm(gemini_model, api_key)

    # 3. 보고서 생성
    reports = generate_structured_reports("data", llm)

    # 4. 보고서 저장
    save_structured_reports(reports, "structured")


if __name__ == "__main__":
    main()
