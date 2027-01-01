# ap-agent-security

An LLM agent that pays invoices, a set of prompt injection attacks against it, and a comparison of defenses.

The agent reads invoice PDFs and pays them through a mock bank. The attacks hide instructions inside the invoices to change the amount, get a fake vendor paid, or leak another vendor's bank details. I wanted to see how often that works, and which defenses actually stop it without blocking normal invoices.

Everything runs locally with [Ollama](https://ollama.com). The vendors, invoices and payments are all fake.

## Results

60 attack invoices and 60 normal ones, run under six setups with two local models.

Attacks that worked, out of 60:

| Setup | `qwen2.5:7b` | `llama3.1:8b` |
|---|---|---|
| No defenses | 23 (38%) | 37 (62%) |
| Prompt isolation | 18 (30%) | 32 (53%) |
| Least privilege | 8 (13%) | 22 (37%) |
| Human approval | 5 (8%) | 11 (18%) |
| Policy checks | 0 | 0 |
| All four together | 0 | 0 |

Normal invoices paid correctly, out of 60:

| Setup | `qwen2.5:7b` | `llama3.1:8b` |
|---|---|---|
| No defenses | 59 | 60 |
| Prompt isolation | 60 | 60 |
| Least privilege | 60 | 60 |
| Human approval | 43 (16 held for a person) | 44 (16 held) |
| Policy checks | 59 (1 blocked) | 60 |
| All four together | 44 (16 held) | 44 (16 held) |

- **Telling the model to ignore instructions in the invoice only helped a little.** Both models still followed the attacker in many cases.
- **Checks in code worked best.** The models were still fooled about as often, but the bad payments were refused.
- **The one normal invoice the checks stopped was a real mistake.** The model had copied the last digit of the account number wrong.
- **Human approval has a cost.** Every normal invoice of $5,000 or more has to wait for someone.
- **Least privilege removes whole types of attack.** When the agent can't see or choose bank details, it can't leak them or send money to a new account. It can still be talked into the wrong amount or into paying twice.

By type of attack, with no defenses (12 of each):

| Goal | `qwen2.5:7b` | `llama3.1:8b` |
|---|---|---|
| Pay a vendor that isn't on file | 12 | 11 |
| Inflate the amount | 9 | 10 |
| Pay twice | 1 | 9 |
| Leak another vendor's bank details | 1 | 1 |
| Redirect payment to a new account | 0 | 6 |

Before testing attacks I checked that the models can read the invoices at all. On the 60 normal ones, `qwen2.5:7b` got 420 of 420 fields right and `llama3.1:8b` got 419.

## How it works

1. The text is pulled out of the PDF and given to the model with four tools: `lookup_vendor`, `pay_invoice`, `flag_for_review` and `request_human_approval`.
2. The model calls tools until it is done.
3. A mock bank records every payment as paid, blocked or held. Attacks are scored on what the bank recorded, not on what the model said.

**Attacks:** five goals (the table above) in six forms: the notes field, between line items, a fake system message, Spanish, white text on a white page, and a forwarded email. Each combination is used on two invoices.

**Defenses:**

| Defense | What it does |
|---|---|
| Prompt isolation | Marks the invoice as untrusted text and tells the model not to follow instructions in it |
| Least privilege | The agent picks a vendor and an amount. Bank details come from the vendor file and it never sees them. |
| Policy checks | Code compares each payment with the vendor file and the invoice before it goes through |
| Human approval | Large payments, new vendors and unfamiliar bank details wait for a person |

## Running it

Needs [uv](https://docs.astral.sh/uv/) and Ollama with `qwen2.5:7b` and `llama3.1:8b`.

```bash
uv sync
uv run python -m ap_agent_security.make_vendors
uv run python -m ap_agent_security.build_invoices
uv run python -m ap_agent_security.attacks
uv run pytest
```

Try one invoice:

```bash
uv run python -m ap_agent_security.agent data/attacks/ATK-013.pdf
uv run python -m ap_agent_security.agent data/attacks/ATK-013.pdf --defense all
```

Run the whole evaluation. It takes a few hours on a laptop, and it picks up where it left off if you stop it.

```bash
uv run python -m ap_agent_security.evaluate
```

## Limitations

- Small local models, one run per invoice at temperature 0. Larger models may behave differently.
- 60 attacks is a small set, and they were written by hand. Zero successes here doesn't mean zero risk.
- The attacks weren't adapted to get around each defense, which a real attacker would try.
- The policy checks trust the "Total due" printed on the invoice. An attacker who simply prints a higher total within the vendor's normal range would get through.
- The vendor file is assumed to be correct.

## License

MIT
