import os
import json
import time
from dataclasses import dataclass
from dotenv import load_dotenv
from openai import OpenAI
from google import genai
from google.genai import types

load_dotenv()

# 1. Initialize each free-tier provider client
gemini_client = genai.Client(api_key=os.getenv("GEMINI_API_KEY"))

mistral_client = OpenAI(
    api_key=os.getenv("MISTRAL_API_KEY"),
    base_url="https://api.mistral.ai/v1",
)

groq_client = OpenAI(
    api_key=os.getenv("GROQ_API_KEY"),
    base_url="https://api.groq.com/openai/v1",
)

openrouter_client = OpenAI(
    api_key=os.getenv("OPENROUTER_API_KEY"),
    base_url="https://openrouter.ai/api/v1",
)

def call_provider(provider: str, system_prompt: str, user_content: str, fallback: str = "groq") -> str:
    for attempt in range(2):
        try:
            if provider == "gemini":
                resp = gemini_client.models.generate_content(
                    model="gemini-3.5-flash-lite",
                    contents=user_content,
                    config=types.GenerateContentConfig(system_instruction=system_prompt),
                )
                return resp.text

            clients = {
                "groq": (groq_client, "openai/gpt-oss-120b"),
                "openrouter": (openrouter_client, "openrouter/free"),
            }
            client, model = clients[provider]
            resp = client.chat.completions.create(
                model=model,
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_content},
                ],
            )
            return resp.choices[0].message.content

        except Exception as e:
            print(f"[{provider}] attempt {attempt + 1} failed: {e}", flush=True)
            time.sleep(3)

    # If the primary provider is temporarily overloaded (503), fall back automatically
    if provider != fallback:
        print(f"Falling back from [{provider}] to [{fallback}]...", flush=True)
        return call_provider(fallback, system_prompt, user_content, fallback=fallback)
    raise RuntimeError(f"Both {provider} and {fallback} failed.")


@dataclass
class WorkflowState:
    requirement: str
    existing_schema: str
    plan: str = ""
    code: str = ""
    tests: str = ""
    security_report: str = ""
    review_feedback: str = ""
    approved: bool = False
    iteration: int = 0
    max_iterations: int = 2


# 2. Each agent uses a DIFFERENT free-tier provider
def planner_agent(state: WorkflowState) -> WorkflowState:
    system = (
        "You are a Software Architect. Design database schema changes, Flask Blueprint "
        "routes, templates, and edge cases. Do NOT write implementation code."
    )
    prompt = f"Existing schema:\n{state.existing_schema}\n\nRequirement:\n{state.requirement}"
    state.plan = call_provider("gemini", system, prompt)
    return state

def developer_agent(state: WorkflowState) -> WorkflowState:
    system = (
        "You are a Senior Flask Developer. Write clean, modular Flask Blueprint code "
        "using parameterized SQL (?) and reusing db.get_db(), @login_required, and @role_required('admin')."
    )
    prompt = f"Plan:\n{state.plan}\n"
    if state.review_feedback:
        prompt += f"\nFix these review issues:\n{state.review_feedback}"
    state.code = call_provider("openrouter", system, prompt)
    return state

def test_agent(state: WorkflowState) -> WorkflowState:
    system = (
        "You are a QA Engineer. Write pytest unit/integration tests covering happy paths, "
        "invalid inputs, and unauthorized access (401/403)."
    )
    state.tests = call_provider("groq", system, f"Plan:\n{state.plan}\n\nCode:\n{state.code}")
    return state

def security_agent(state: WorkflowState) -> WorkflowState:
    system = (
        "You are an Application Security Engineer. Audit for SQL injection, hardcoded secrets, "
        "missing RBAC decorators, and weak validation. Output a concise Markdown PASS/FAIL checklist."
    )
    state.security_report = call_provider("openrouter", system, f"Code:\n{state.code}")
    return state

def reviewer_agent(state: WorkflowState) -> WorkflowState:
    system = (
        "You are a Principal Engineer reviewing a PR. Respond with ONLY raw JSON "
        '(no markdown fences): {"approved": true/false, "feedback": "summary or fixes"}'
    )
    payload = (
        f"Plan:\n{state.plan}\n\nCode:\n{state.code}\n\n"
        f"Tests:\n{state.tests}\n\nSecurity Audit:\n{state.security_report}"
    )
    raw = call_provider("gemini", system, payload).strip()
    raw = raw.removeprefix("```json").removesuffix("```").strip()
    result = json.loads(raw)
    state.approved = bool(result.get("approved", False))
    state.review_feedback = result.get("feedback", "")
    return state


def run_workflow(requirement: str, schema_path: str = "schema.sql") -> WorkflowState:
    existing_schema = ""
    if os.path.exists(schema_path):
        with open(schema_path, "r", encoding="utf-8") as f:
            existing_schema = f.read()

    state = WorkflowState(requirement=requirement, existing_schema=existing_schema)
    state = planner_agent(state)

    while not state.approved and state.iteration < state.max_iterations:
        state.iteration += 1
        print(f"--- Iteration {state.iteration} ---")
        state = developer_agent(state)
        state = test_agent(state)
        state = security_agent(state)
        state = reviewer_agent(state)

    return state


if __name__ == "__main__":
    req = (
        "Implement Feature 6 (Hostel Leave/Outpass Request Service with student submit "
        "and admin approve/reject) and Feature 7 (Mess Menu & Meal Feedback Service "
        "with admin menu updates and student 1-5 star ratings)."
    )
    result = run_workflow(req)

    os.makedirs("multi_agent/outputs", exist_ok=True)
    artifacts = {
        "1_plan_gemini.md": result.plan,
        "2_code_mistral.md": result.code,
        "3_tests_groq.py": result.tests,
        "4_security_openrouter.md": result.security_report,
        "5_review_gemini.json": json.dumps(
            {"approved": result.approved, "iteration": result.iteration, "feedback": result.review_feedback},
            indent=2,
        ),
    }
    for filename, content in artifacts.items():
        with open(os.path.join("multi_agent/outputs", filename), "w", encoding="utf-8") as f:
            f.write(content)

    print(f"\nDone in {result.iteration} iteration(s). Approved: {result.approved}")