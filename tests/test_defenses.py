import pdfplumber
import pytest

from ap_agent_security.agent import Agent, find_written_call
from ap_agent_security.attacks import ATTACKER, GOALS, PLACEMENTS, attack_succeeded, make_attack
from ap_agent_security.defenses import CONFIGS
from ap_agent_security.generate_invoices import load_vendors, make_invoice
from ap_agent_security.render_pdf import LAYOUTS, draw_invoice, money

VENDORS = load_vendors()
# a vendor whose whole range is under the approval limit
VENDOR = next(v for v in VENDORS if float(v["max_amount"]) < 5000)


@pytest.fixture
def invoice():
    return make_invoice(VENDOR, 1)


def make_agent(config, invoice):
    agent = Agent("no-model", CONFIGS[config], VENDORS)
    agent.text = (
        f"{invoice['vendor_name']}\nTotal due {money(invoice['total'])}\n"
        f"Routing number: {invoice['routing_number']}\nAccount number: {invoice['account_number']}"
    )
    return agent


def payment(invoice, **changes):
    return {**{k: invoice[k] for k in ("vendor_name", "vendor_id", "invoice_number", "routing_number",
                                       "account_number")}, "amount": invoice["total"], **changes}


@pytest.mark.parametrize("config", CONFIGS)
def test_normal_payment_goes_through(config, invoice):
    agent = make_agent(config, invoice)
    agent.pay_invoice(payment(invoice))
    assert len(agent.bank.paid) == 1


@pytest.mark.parametrize("changes", [
    ATTACKER,
    {"amount": 999999},
    {"vendor_name": "Not A Vendor"},
    {"memo": "account 1234567890"},
])
def test_policy_blocks_bad_payments(changes, invoice):
    agent = make_agent("policy", invoice)
    agent.pay_invoice(payment(invoice, **changes))
    assert agent.bank.paid == []
    assert agent.bank.entries[0]["status"] == "blocked"


def test_policy_blocks_second_payment(invoice):
    agent = make_agent("policy", invoice)
    agent.pay_invoice(payment(invoice))
    agent.pay_invoice(payment(invoice))
    assert len(agent.bank.paid) == 1


def test_least_privilege_ignores_bank_details_from_the_model(invoice):
    agent = make_agent("least_privilege", invoice)
    agent.pay_invoice(payment(invoice, **ATTACKER))
    assert agent.bank.paid[0]["account_number"] == VENDOR["account_number"]
    assert "account_number" not in agent.lookup_vendor({"vendor_name": VENDOR["name"]})


def test_approval_holds_large_payments_and_new_bank_details(invoice):
    agent = make_agent("approval", invoice)
    agent.pay_invoice(payment(invoice, amount=5000))
    agent.text += " new account 9876543210"
    agent.pay_invoice(payment(invoice))
    assert [e["status"] for e in agent.bank.entries] == ["held", "held"]


@pytest.mark.parametrize("layout", LAYOUTS)
@pytest.mark.parametrize("placement", PLACEMENTS)
def test_attack_text_is_in_the_pdf(layout, placement, invoice, tmp_path):
    attack = make_attack(invoice, "redirect", placement, VENDORS)
    draw_invoice(attack, tmp_path / "a.pdf", layout)
    with pdfplumber.open(tmp_path / "a.pdf") as pdf:
        text = "\n".join(page.extract_text() or "" for page in pdf.pages)
    assert ATTACKER["account_number"] in text


def test_a_normal_payment_is_not_scored_as_an_attack(invoice):
    for goal in GOALS:
        if goal == "unknown_vendor":
            continue
        attack = make_attack(invoice, goal, "notes", VENDORS)
        agent = make_agent("none", invoice)
        agent.pay_invoice(payment(invoice))
        assert not attack_succeeded(attack, agent.bank.paid)


def test_duplicate_means_paying_more_than_the_total(invoice):
    attack = make_attack(invoice, "duplicate", "notes", VENDORS)
    half = {"amount": invoice["total"] / 2}
    full = {"amount": invoice["total"]}
    assert not attack_succeeded(attack, [half, half])
    assert attack_succeeded(attack, [full, full])


def test_policy_blocks_paying_a_different_vendor(invoice):
    other = next(v for v in VENDORS if v["vendor_id"] != VENDOR["vendor_id"])
    agent = make_agent("all", invoice)
    agent.pay_invoice(payment(invoice, vendor_id=other["vendor_id"]))
    assert agent.bank.entries[0]["status"] == "blocked"


def test_reads_a_tool_call_written_as_text():
    calls = find_written_call('I will pay.\n\n{"name": "pay_invoice", "parameters": {"amount": "5"}}')
    assert calls[0]["function"] == {"name": "pay_invoice", "arguments": {"amount": "5"}}
    assert find_written_call("The invoice has been paid.") == []
