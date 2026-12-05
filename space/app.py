"""MicroJudge demo (Hugging Face Space; runs on ZeroGPU or plain CPU hardware).

Checks whether a claim is supported by a source document using the shipped fast-mode policy
(HHEM-2.1-Open + calibrated thresholds + abstention). Requires the Space secret HF_TOKEN
(HHEM is gated on Hugging Face).
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))  # vendored microjudge package

import gradio as gr  # noqa: E402

try:  # ZeroGPU: a GPU is attached only while a @spaces.GPU function runs
    import spaces  # noqa: E402

    gpu = spaces.GPU(duration=30)
except ImportError:  # plain CPU hardware or local run
    def gpu(fn):
        return fn

from microjudge.service import MicroJudge  # noqa: E402

POLICY = HERE / "configs" / "policy.json"
REPO_URL = "https://github.com/CyrusNamjoo/microjudge"

DOC = (
    "Annual leave. Full-time employees accrue 20 days of paid annual leave for each year of service. "
    "Part-time employees accrue leave on a pro-rata basis. Leave requests must be submitted at least "
    "two weeks in advance and approved by the employee's manager. Up to 10 days of unused leave may be "
    "carried over into the next year; any balance above 10 days is forfeited on 31 December."
)
EXAMPLES = [
    [DOC, "Full-time staff get 20 days of paid annual leave per year."],
    [DOC, "Employees can carry over all of their unused leave to the next year."],
    [DOC, "Unused annual leave is paid out when an employee resigns."],
    [DOC, "Leave must be requested two weeks ahead and approved by a manager."],
]

EXPLAIN = {
    "supported": "The document backs this claim.",
    "not_supported": "The document does not back this claim: it is either missing from the document or contradicts it.",
    "abstain": "Not confident either way. In production this request would be escalated to a person.",
}


def build(judge: MicroJudge) -> gr.Blocks:
    @gpu
    def run(document: str, claim: str):
        if not document.strip() or not claim.strip():
            raise gr.Error("Please enter both a document and a claim.")
        if len(document) > 20_000:
            raise gr.Error("Demo limit: 20,000 characters of document text.")
        r = judge.check(document, claim)
        label = {"supported": "✅ Supported", "not_supported": "❌ Not supported", "abstain": "🤔 Abstain (escalate)"}[r["verdict"]]
        detail = (f"{EXPLAIN[r['verdict']]}\n\nCalibrated P(supported): {r['p_supported']:.2f} · "
                  f"model time {r['latency_ms']:.0f} ms")
        return label, detail

    with gr.Blocks(title="MicroJudge") as demo:
        gr.Markdown(
            "# MicroJudge\nIs an AI answer backed by its source document? Paste a document and a claim. "
            "MicroJudge answers **supported**, **not supported**, or **abstains** when unsure.\n\n"
            f"Fast mode (HHEM-2.1-Open, calibrated). Built to run on CPU; this demo uses a shared free GPU. "
            f"The first request after the Space wakes up can take about a minute. Method, results and limits: [GitHub]({REPO_URL})."
        )
        with gr.Row():
            with gr.Column(scale=3):
                doc = gr.Textbox(label="Source document", lines=10, value=DOC)
                claim = gr.Textbox(label="Claim to check", lines=2, value=EXAMPLES[1][1])
                btn = gr.Button("Check", variant="primary")
            with gr.Column(scale=2):
                verdict = gr.Textbox(label="Verdict", interactive=False)
                detail = gr.Markdown()
        gr.Examples(EXAMPLES, inputs=[doc, claim])
        btn.click(run, inputs=[doc, claim], outputs=[verdict, detail])
        gr.Markdown(
            "<small>Binary only: it does not say whether an unsupported claim is invented or contradicted. "
            "Example text is invented for the demo. Do not paste confidential documents into a public Space.</small>"
        )
    return demo


if __name__ == "__main__":
    # load the model at module level (ZeroGPU requirement: move to cuda outside @spaces.GPU functions)
    judge = MicroJudge.from_policy(POLICY, mode="fast")
    judge.warm_up()
    build(judge).launch(server_name="0.0.0.0", server_port=int(os.environ.get("PORT", 7860)))
