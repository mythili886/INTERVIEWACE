
import streamlit as st
from backend.questions import get_roles, get_questions
from backend.ai_evaluator import evaluate_answer

st.set_page_config(
    page_title="INTERVIEWACE",
    page_icon="🎯",
    layout="wide"
)

# Initialize session state
defaults = {
    "started": False,
    "role": None,
    "questions": [],
    "question_index": 0,
    "results": [],
    "current_result": None,
    "answer": ""
}

for key, value in defaults.items():
    if key not in st.session_state:
        st.session_state[key] = value


# Custom styling
st.markdown("""
<style>
.stApp {
    background-color: #f5f7fb;
}
.main-title {
    font-size: 42px;
    font-weight: 800;
    color: #253858;
}
.subtitle {
    color: #64748b;
    font-size: 18px;
}
</style>
""", unsafe_allow_html=True)


# Header
st.markdown(
    '<div class="main-title">🎯 INTERVIEWACE</div>',
    unsafe_allow_html=True
)
st.markdown(
    '<div class="subtitle">Practise Before the Real Interview</div>',
    unsafe_allow_html=True
)

st.divider()


# Sidebar
with st.sidebar:
    st.title("INTERVIEWACE")
    st.caption("AI Mock Interview Platform")
    st.divider()

    st.write("### Interview Features")
    st.write("🎯 Role-based questions")
    st.write("🤖 Gemini AI evaluation")
    st.write("📊 Performance scoring")
    st.write("💡 Personalized feedback")

    st.divider()
    st.caption("Version 1.0")


# Welcome page
if not st.session_state.started:

    st.subheader("Welcome to Your Mock Interview!")

    st.write(
        "Improve your interview skills with role-based "
        "questions and AI-powered feedback."
    )

    roles = get_roles()

    selected_role = st.selectbox(
        "Select your interview role",
        roles
    )

    st.info("Your interview will contain five questions.")

    if st.button("Start Interview 🚀", type="primary"):

        st.session_state.role = selected_role
        st.session_state.questions = get_questions(selected_role)
        st.session_state.question_index = 0
        st.session_state.results = []
        st.session_state.current_result = None
        st.session_state.answer = ""
        st.session_state.started = True

        st.rerun()


# Interview page
else:

    role = st.session_state.role
    questions = st.session_state.questions
    index = st.session_state.question_index

    st.subheader(f"💼 {role} Interview")

    st.progress(
        min((index + 1) / len(questions), 1.0)
    )

    if index < len(questions):

        st.write(
            f"Question {index + 1} of {len(questions)}"
        )

        st.markdown(f"### {questions[index]}")

        if st.session_state.current_result is None:

            answer = st.text_area(
                "Your Answer",
                key="answer",
                height=160,
                placeholder="Type your answer here..."
            )

            if st.button("Submit Answer", type="primary"):

                if not answer.strip():
                    st.warning("Please enter your answer.")
                else:
                    with st.spinner("Gemini is evaluating your answer..."):
                        try:
                            result = evaluate_answer(
                                questions[index],
                                answer,
                                role
                            )

                            st.session_state.current_result = result
                            st.session_state.results.append(result)
                            st.rerun()

                        except Exception as error:
                            st.error(str(error))

        else:

            result = st.session_state.current_result

            st.success("Answer evaluated successfully!")

            st.metric("Your Score", f"{result['score']}/10")
            st.write(f"**Rating:** {result['rating']}")

            st.write("### 💪 Strengths")
            for item in result["strengths"]:
                st.write(f"✅ {item}")

            st.write("### 📌 Areas to Improve")
            for item in result["improvements"]:
                st.write(f"🔹 {item}")

            st.write("### 📝 Detailed Feedback")
            st.write(result["feedback"])

            st.write("### ⭐ Sample Improved Answer")
            st.info(result["sample_answer"])

            if st.button("Next Question ➡️", type="primary"):

                st.session_state.question_index += 1
                st.session_state.current_result = None
                st.session_state.answer = ""

                st.rerun()

    else:

        st.balloons()

        st.subheader("🎉 Interview Completed!")

        total_score = sum(
            result["score"]
            for result in st.session_state.results
        )

        st.metric("Final Score", f"{total_score}/50")

        st.write(f"**Role:** {role}")
        st.write(
            f"**Questions Completed:** "
            f"{len(st.session_state.results)}"
        )

        st.write("### Your Performance")

        for i, result in enumerate(
            st.session_state.results, start=1
        ):
            st.write(
                f"Question {i}: {result['score']}/10 "
                f"– {result['rating']}"
            )

        if st.button("Start New Interview 🔄"):

            for key, value in defaults.items():
                st.session_state[key] = value

            st.rerun()
