import io
import os
from google import genai
from pypdf import PdfReader
import streamlit as st

CHAT_MODEL = "gemini-3.5-flash-lite"


def extract_text_from_upload(uploaded_file) -> str:
    """استخراج النص من ملف PDF أو TXT مرفوع."""
    if uploaded_file is None:
        return ""

    file_name = uploaded_file.name.lower()
    raw_bytes = uploaded_file.getvalue()

    if file_name.endswith(".txt"):
        return raw_bytes.decode("utf-8", errors="ignore").strip()

    if file_name.endswith(".pdf"):
        reader = PdfReader(io.BytesIO(raw_bytes))
        pages_text = []
        for page in reader.pages:
            page_content = page.extract_text() or ""
            if page_content.strip():
                pages_text.append(page_content.strip())
        return "\n\n".join(pages_text).strip()

    return ""


def generate_quiz(
    client: genai.Client,
    lesson_text: str,
    language: str,
    question_type: str,
    num_questions: int,
    difficulty: str,
    output_mode: str,
    subject_grade: str = "",
    lesson_title: str = "",
) -> str:
    """توليد أسئلة اختبار مناسبة لمعلمة المدرسة اعتماداً على نص الدرس فقط."""
    header_info = ""
    if subject_grade.strip() or lesson_title.strip():
        header_info = (
            f"أضف في بداية الاختبار ترويسة منظمة تتضمن:\n"
            f"- المادة / الصف: {subject_grade.strip() or 'غير محدد'}\n"
            f"- عنوان الدرس: {lesson_title.strip() or 'غير محدد'}\n"
            f"- الاسم: ............................   التاريخ: .... / .... / 2026\n\n"
        )

    if output_mode == "ورقة الأسئلة للطلاب فقط":
        answer_instruction = (
            "3. اعرض الأسئلة فقط بشكل مرتب وجاهز للطباعة للطلاب، "
            "ولا تكتب الإجابات الصحيحة أو الشرح في النهاية."
        )
    else:
        answer_instruction = (
            "3. بعد نهاية الأسئلة، أضف قسماً منفصلاً بعنوان 'نموذج الإجابة والشرح للمعلّمة' "
            "يوضح الإجابة الصحيحة لكل سؤال وسبباً مختصراً لصحتها بالاعتماد على النص."
        )

    prompt = f"""أنت مساعد تربوي خبير تساعد معلمة المدرسة في إعداد أوراق العمل والاختبارات بسرعة ودقة.
أنشئ اختباراً اعتماداً على نص الدرس المرفق فقط دون إضافة معلومات خارجية غير مدعومة بالنص.

الإعدادات المطلوبة:
- لغة الأسئلة: {language}
- نوع الأسئلة: {question_type}
- عدد الأسئلة: {num_questions}
- مستوى الصعوبة: {difficulty}

التنسيق المطلوب:
{header_info}1. اعرض الأسئلة مرقمة بوضوح وبصياغة تربوية سليمة مناسبة للطلاب.
2. إذا كان النوع 'اختيار من متعدد'، ضع 4 خيارات واضحة لكل سؤال (أ، ب، ج، د).
{answer_instruction}

نص الدرس:
{lesson_text}
"""
    response = client.models.generate_content(
        model=CHAT_MODEL,
        contents=prompt,
    )
    return response.text or "لم يتم توليد أي محتوى."


def clear_lesson_text() -> None:
    st.session_state["lesson_input"] = ""
    st.session_state["last_uploaded_name"] = ""


def set_quick_questions(count: int) -> None:
    st.session_state["num_questions_slider_v2"] = count


def main() -> None:
    st.set_page_config(
        page_title="صانع الأسئلة والاختبارات للمعلمة",
        page_icon="📝",
        layout="centered",
    )
    st.markdown(
        """
        <style>
        .stApp, [data-testid="stMarkdownContainer"], .stMarkdown, p, li, ul, ol, h1, h2, h3, h4 {
            direction: rtl !important;
            text-align: right !important;
        }

        [data-testid="stMarkdownContainer"] ul,
        [data-testid="stMarkdownContainer"] ol {
            padding-right: 1.5rem !important;
            padding-left: 0 !important;
            margin-right: 0 !important;
        }

        input, textarea, select {
            direction: rtl !important;
            text-align: right !important;
        }
        </style>
        """,
        unsafe_allow_html=True,
    )
    if "lesson_input" not in st.session_state:
        st.session_state["lesson_input"] = ""
    if "num_questions_slider_v2" not in st.session_state:
        st.session_state["num_questions_slider_v2"] = 5
    if "last_uploaded_name" not in st.session_state:
        st.session_state["last_uploaded_name"] = ""
    st.title("📝 صانع الأسئلة والاختبارات من الدروس")
    st.caption("نسخة المعلمة: ارفعي ملف PDF/TXT أو الصقي نص الدرس لتوليد اختبار منظم في ثوانٍ.")

    api_key = os.environ.get("GEMINI_API_KEY") or st.secrets.get("GEMINI_API_KEY", "")
    if not api_key:
        st.warning("يرجى ضبط متغير البيئة GEMINI_API_KEY قبل توليد الأسئلة.")
        st.stop()

    client = genai.Client(api_key=api_key)

    meta_col1, meta_col2 = st.columns(2)
    with meta_col1:
        subject_grade = st.text_input(
            "المادة / الصف (اختياري)",
            placeholder="مثال: العلوم - الصف الرابع",
        )
    with meta_col2:
        lesson_title = st.text_input(
            "عنوان الدرس (اختياري)",
            placeholder="مثال: الجهاز الهضمي",
        )

    uploaded_file = st.file_uploader(
        "أو ارفعي ملف الدرس (PDF أو TXT)",
        type=["pdf", "txt"],
    )
    if uploaded_file is not None and uploaded_file.name != st.session_state["last_uploaded_name"]:
        extracted_text = extract_text_from_upload(uploaded_file)
        st.session_state["last_uploaded_name"] = uploaded_file.name
        if extracted_text:
            st.session_state["lesson_input"] = extracted_text
            st.success(f"تم استخراج النص من الملف: {uploaded_file.name}")
        else:
            st.warning("لم يتم العثور على نص قابل للقراءة في هذا الملف (قد يكون ممسوحاً كصور فقط).")

    text_header_col1, text_header_col2 = st.columns([4, 1])
    with text_header_col1:
        st.markdown("**نص الدرس**")
    with text_header_col2:
        st.button("مسح النص 🗑️", on_click=clear_lesson_text, use_container_width=True)

    lesson_text = st.text_area(
        "نص الدرس",
        key="lesson_input",
        height=200,
        label_visibility="collapsed",
        placeholder="الصقي هنا فقرة أو ملخص الدرس لتوليد الأسئلة منه...",
    )

    col1, col2 = st.columns(2)
    with col1:
        language = st.selectbox(
            "لغة الأسئلة",
            options=["العربية", "الألمانية (Deutsch)"],
        )
        question_type = st.selectbox(
            "نوع الأسئلة",
            options=[
                "اختيار من متعدد",
                "صح وخطأ",
                "أسئلة قصيرة",
                "متنوع (اختيار من متعدد، صح وخطأ، قصيرة)",
            ],
        )
        output_mode = st.selectbox(
            "طريقة عرض النتيجة",
            options=[
                "الأسئلة + نموذج الإجابة للمعلّمة",
                "ورقة الأسئلة للطلاب فقط",
            ],
        )

    with col2:
        num_questions = st.slider(
            "عدد الأسئلة",
            min_value=3,
            max_value=100,
            step=1,
            key="num_questions_slider_v2",
        )
        q_btn1, q_btn2, q_btn3 = st.columns(3)
        with q_btn1:
            st.button("10 أسئلة", on_click=set_quick_questions, args=(10,), use_container_width=True)
        with q_btn2:
            st.button("25 سؤالاً", on_click=set_quick_questions, args=(25,), use_container_width=True)
        with q_btn3:
            st.button("50 سؤالاً", on_click=set_quick_questions, args=(50,), use_container_width=True)

        difficulty = st.selectbox(
            "مستوى الصعوبة",
            options=[
                "مراجعة أساسية (مناسب للمبتدئين)",
                "تقويم الفهم (متوسط)",
                "تحدّي وتفكير (متقدم)",
            ],
        )

    if st.button("توليد الاختبار ✨", type="primary", use_container_width=True):
        if not lesson_text.strip():
            st.error("يرجى إدخال نص الدرس أو رفع ملف أولاً.")
        else:
            with st.spinner("جاري إعداد الأسئلة وتنسيق الورقة..."):
                result = generate_quiz(
                    client=client,
                    lesson_text=lesson_text.strip(),
                    language=language,
                    question_type=question_type,
                    num_questions=num_questions,
                    difficulty=difficulty,
                    output_mode=output_mode,
                    subject_grade=subject_grade,
                    lesson_title=lesson_title,
                )
            st.session_state["last_quiz_result"] = result

    if "last_quiz_result" in st.session_state and st.session_state["last_quiz_result"]:
        st.divider()
        st.markdown(st.session_state["last_quiz_result"])
        st.download_button(
            label="تحميل الاختبار كملف نصي 📥",
            data=st.session_state["last_quiz_result"],
            file_name=f"اختبار_{lesson_title.strip() or 'الدرس'}.txt",
            mime="text/plain",
        )


if __name__ == "__main__":
    main()
