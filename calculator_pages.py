#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
World Daily Brief — free calculator pages (hub + High-Yield Savings & Compound Interest).

Imported and called by build.py. Uses build.py's head_block / page_shell / in_article_ad /
esc helpers so the existing header, footer, GA4 and AdSense (slot 6550255881) stay intact.
All math runs 100% client-side in static/assets/calculators/compound-interest.js;
no external scripts, no server calls, no cookies or storage.
"""

from __future__ import annotations

import math

CALC_LASTMOD = "2027-01-01"

DISCLAIMER = "※ Estimate for educational purposes only. Actual interest varies by bank, fees, and taxes."

FREQ_PER_YEAR = {"monthly": 12, "daily": 365, "annually": 1}
FREQ_LABEL = {"monthly": "Monthly", "daily": "Daily", "annually": "Annually"}

# Default example shown server-side (also the JS default):
# $10,000 initial deposit, $500/month, 4.50% APY, 10 years, compounded monthly.
DEFAULTS = {"initial": 10000.0, "monthly": 500.0, "apy": 4.5, "years": 10, "frequency": "monthly"}

# ---------------------------------------------------------------------------
# FAQ (on-page copy + FAQPage JSON-LD)
# ---------------------------------------------------------------------------

COMPOUND_FAQ = [
    (
        "How much will $10,000 earn at 4.50% APY in 10 years?",
        "With monthly compounding and no monthly deposits, $10,000 grows to $15,669.93 in 10 years — $5,669.93 of interest. "
        "If you add $500 a month, you contribute $70,000 in total and end with $91,268.96 ($21,268.96 interest). "
        "Switch the compounding frequency to daily or annually to see how it changes the result.",
    ),
    (
        "What formula does the calculator use?",
        "Balance = P × (1 + r ÷ n)^(n×t) + C × [((1 + r ÷ n)^(n÷12))^(12×t) − 1] ÷ [((1 + r ÷ n)^(n÷12)) − 1], "
        "where P is the initial deposit, C is the monthly contribution added at the end of each month, r is the annual rate, "
        "n is 12 for monthly, 365 for daily or 1 for annual compounding, and t is the number of years. "
        "The effective APY shown in the results is (1 + r ÷ n)^n − 1.",
    ),
    (
        "Is APY the same as an interest rate? Why is the effective APY higher than what I typed?",
        "APY (annual percentage yield) is the yearly return after compounding is included; the interest rate is the rate before "
        "compounding. Banks and credit unions must quote APY on savings accounts. This calculator applies the rate you enter "
        "before compounding at the frequency you pick, so 4.50% compounded monthly works out to 4.59% effective APY. "
        "To match an advertised APY exactly, choose Annually, or enter the account's nominal rate with the compounding schedule "
        "from its rate sheet.",
    ),
    (
        "Are monthly contributions added at the start or the end of each month?",
        "At the end of each month. A deposit made at the end of month one earns interest for the remaining months of the term, "
        "and the first month's deposit earns nothing in the month it is made. Depositing at the start of each month would add "
        "roughly one extra month of growth on every deposit, so the ending balance would be slightly higher.",
    ),
    (
        "Does the calculator include taxes or fees?",
        "No. Interest is taxable as ordinary income in the year it is paid, and banks send Form 1099-INT when you earn $10 or more "
        "in interest. Account fees, early-closing fees and taxes are not deducted, so your actual return will be lower. "
        "As the result card notes: “※ Estimate for educational purposes only. Actual interest varies by bank, fees, and taxes.”",
    ),
    (
        "What is a realistic APY for a high-yield savings account in 2027?",
        "As of December 24–25, 2026, online high-yield savings accounts were listed at roughly 4.25%–4.60% APY, while the FDIC "
        "national average savings rate was 0.43% (December 21, 2026). APYs are variable and can change at any time — often after "
        "the bank's next rate decision — so treat any rate you enter as a scenario, not a guarantee.",
    ),
    (
        "Is my money safe in a high-yield savings account?",
        "If the bank is FDIC-insured, deposits are covered up to $250,000 per depositor, per insured bank, per ownership category. "
        "Credit unions have the same coverage through the NCUA, and online banks are subject to the same rules. "
        "Our guide to high-yield savings accounts explains how to check coverage and compare accounts.",
    ),
    (
        "Can I use this calculator for a CD or a bond instead?",
        "Yes — enter the CD's rate and term and pick the compounding frequency from its disclosure. A CD locks the rate for the "
        "term, while a savings APY is variable. Early withdrawal penalties, which can wipe out the interest on a CD, are not "
        "included in the estimate.",
    ),
]


# ---------------------------------------------------------------------------
# Python mirror of the JS math (used only to pre-render the default example)
# ---------------------------------------------------------------------------

def _round2(x: float) -> float:
    return math.floor(x * 100 + 0.5 + 1e-9) / 100


def _usd(x: float) -> str:
    v = _round2(float(x))
    neg = v < 0
    whole, cents = f"{abs(v):,.2f}".split(".")
    return ("-$" if neg else "$") + whole + "." + cents


def _pct(x: float, digits: int = 2) -> str:
    return f"{x:.{digits}f}%"


def _compact_usd(v: float) -> str:
    v = float(v or 0)
    if v >= 1e9:
        return "$" + f"{v / 1e9:.1f}".rstrip("0").rstrip(".") + "B"
    if v >= 1e6:
        return "$" + f"{v / 1e6:.1f}".rstrip("0").rstrip(".") + "M"
    if v >= 1e4:
        return "$" + str(int(math.floor(v / 1e3 + 0.5))) + "k"
    if v >= 1e3:
        return "$" + f"{v / 1e3:.1f}".rstrip("0").rstrip(".") + "k"
    return "$" + str(int(math.floor(v + 0.5)))


def _year_word(y: int) -> str:
    return f"{y} year" if y == 1 else f"{y} years"


def calc_compound(initial: float = DEFAULTS["initial"], monthly: float = DEFAULTS["monthly"],
                  apy: float = DEFAULTS["apy"], years: int = DEFAULTS["years"],
                  frequency: str = DEFAULTS["frequency"]) -> dict:
    """Same model as CompoundCalc.calc() in compound-interest.js."""
    frequency = frequency if frequency in FREQ_PER_YEAR else "monthly"
    n = FREQ_PER_YEAR[frequency]
    i = (apy / 100.0) / n
    mf = (1 + i) ** (n / 12.0)

    def balance(y: float) -> float:
        grown = initial * (1 + i) ** (n * y)
        if monthly == 0:
            return grown
        if i == 0:
            return grown + monthly * 12 * y
        return grown + monthly * (mf ** (12 * y) - 1) / (mf - 1)

    months = 12 * years
    ending = _round2(balance(years))
    total_contrib = _round2(initial + monthly * months)
    total_interest = _round2(ending - total_contrib)
    effective_apy = ((1 + i) ** n - 1) * 100.0

    yearly = []
    prev_end = _round2(initial)
    for y in range(1, years + 1):
        end = _round2(balance(y))
        contrib_this_year = _round2(monthly * 12)
        interest_y = _round2(end - prev_end - contrib_this_year)
        contributed_to_date = _round2(initial + monthly * 12 * y)
        yearly.append({
            "year": y,
            "startBalance": prev_end,
            "contributions": contrib_this_year,
            "interest": interest_y,
            "endBalance": end,
            "totalContributions": contributed_to_date,
            "totalInterest": _round2(end - contributed_to_date),
        })
        prev_end = end

    return {
        "frequency": frequency,
        "frequencyLabel": FREQ_LABEL[frequency],
        "periodsPerYear": n,
        "periodicRate": i,
        "initial": initial,
        "monthly": monthly,
        "apy": apy,
        "years": years,
        "months": months,
        "effectiveApy": effective_apy,
        "endingBalance": ending,
        "totalContributions": total_contrib,
        "totalInterest": total_interest,
        "interestToContributions": (total_interest / total_contrib * 100.0) if total_contrib > 0 else 0.0,
        "interestShare": (total_interest / ending * 100.0) if ending > 0 else 0.0,
        "yearly": yearly,
    }


def _describe_plan(r: dict) -> str:
    bits = []
    if r["initial"] > 0:
        bits.append(_usd(r["initial"]) + " initial deposit")
    if r["monthly"] > 0:
        bits.append(_usd(r["monthly"]) + "/month")
    dep = " + ".join(bits) if bits else "No deposits"
    return (f"{dep} at {r['apy']:.2f}% APY, compounded {r['frequencyLabel'].lower()}, "
            f"for {_year_word(r['years'])}")


def _build_note(r: dict) -> str:
    if r["totalContributions"] <= 0:
        return "Enter a deposit or a monthly contribution to see your savings grow."
    if r["totalInterest"] <= 0:
        return (f"With a {r['apy']:.2f}% APY, the ending balance equals your total contributions of "
                f"{_usd(r['totalContributions'])}.")
    return (f"After {_year_word(r['years'])}, {_usd(r['totalContributions'])} in contributions grows to "
            f"{_usd(r['endingBalance'])} — {_usd(r['totalInterest'])} of that is interest earned.")


def _yearly_rows_html(r: dict) -> str:
    out = []
    for row in r["yearly"]:
        out.append(
            f'<tr><th scope="row">Year {row["year"]}</th>'
            f'<td class="num">{_usd(row["startBalance"])}</td>'
            f'<td class="num">{_usd(row["contributions"])}</td>'
            f'<td class="num">{_usd(row["interest"])}</td>'
            f'<td class="num"><strong>{_usd(row["endBalance"])}</strong></td></tr>'
        )
    return "".join(out)


def _yearly_foot_html(r: dict) -> str:
    return (
        f'<tr><th scope="row">Total after {_year_word(r["years"])}</th>'
        f'<td class="num">—</td>'
        f'<td class="num">{_usd(r["totalContributions"])}</td>'
        f'<td class="num">{_usd(r["totalInterest"])}</td>'
        f'<td class="num">{_usd(r["endingBalance"])}</td></tr>'
    )


def _chart_svg(r: dict, width: int = 640) -> str:
    """Server-side default chart (same layout as CompoundCalc.buildChartSvg)."""
    W = max(280, int(width))
    H = 230 if W < 460 else 250
    pad_l, pad_r, pad_t, pad_b = 50, 10, 14, 30
    plot_w = W - pad_l - pad_r
    plot_h = H - pad_t - pad_b
    rows = r["yearly"]
    if not rows:
        return ""
    Y = len(rows)
    max_v = rows[-1]["endBalance"] or 1
    band = plot_w / Y
    bar_w = max(3, min(26, band * 0.66))
    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="100%" height="{H}" '
        f'aria-hidden="true" focusable="false">'
    ]
    for frac in (0, 0.5, 1):
        gy = pad_t + plot_h - frac * plot_h
        parts.append(
            f'<line x1="{pad_l}" y1="{gy:.1f}" x2="{W - pad_r}" y2="{gy:.1f}" stroke="#ddd6c5" stroke-width="1"></line>'
        )
        parts.append(
            f'<text x="{pad_l - 6}" y="{gy + 4:.1f}" text-anchor="end" font-size="11" fill="#5b6b7d">'
            f'{_compact_usd(frac * max_v)}</text>'
        )
    for idx, row in enumerate(rows):
        x = pad_l + idx * band + (band - bar_w) / 2
        base = pad_t + plot_h
        total_h = max(0.0, (row["endBalance"] / max_v) * plot_h)
        contrib_h = min(total_h, max(0.0, (row["totalContributions"] / max_v) * plot_h))
        interest_h = max(0.0, total_h - contrib_h)
        tip = (f'Year {row["year"]}: {_usd(row["endBalance"])} balance — '
               f'{_usd(row["totalContributions"])} contributed + {_usd(row["totalInterest"])} interest')
        parts.append(f'<g><title>{tip}</title>')
        if contrib_h > 0:
            parts.append(
                f'<rect x="{x:.1f}" y="{base - contrib_h:.1f}" width="{bar_w:.1f}" height="{contrib_h:.1f}" '
                f'fill="#163e66" rx="1"></rect>'
            )
        if interest_h > 0.05:
            parts.append(
                f'<rect x="{x:.1f}" y="{base - total_h:.1f}" width="{bar_w:.1f}" height="{interest_h:.1f}" '
                f'fill="#c9962e" rx="1"></rect>'
            )
        parts.append("</g>")
    max_labels = max(2, int(plot_w // 34))
    step = max(1, math.ceil(Y / max_labels))
    label_idx = [li for li in range(Y) if (li + 1) % step == 0 or li == Y - 1]
    if len(label_idx) >= 2 and (label_idx[-1] - label_idx[-2]) < max(1, step // 2):
        label_idx.pop(-2)
    for j in label_idx:
        cx = pad_l + j * band + band / 2
        parts.append(
            f'<text x="{cx:.1f}" y="{H - 10}" text-anchor="middle" font-size="11" fill="#5b6b7d">'
            f'{rows[j]["year"]}</text>'
        )
    parts.append("</svg>")
    return "".join(parts)


CREDIT_FAQ = [
    (
        "How is credit utilization calculated?",
        "Add up the balances on your revolving accounts (credit cards and lines of credit), add up their credit limits, then "
        "divide the total balance by the total limit and multiply by 100. Example: $9,000 in balances on $20,000 of limits "
        "is 45% utilization. The ratio is calculated from the balances and limits on your credit reports, which can differ from "
        "what you see in your banking app today. Per-card utilization uses only that card's balance and limit.",
    ),
    (
        "Is 30% a hard limit for a good credit score?",
        "No. 30% is a common guideline, not a score cutoff. The CFPB says experts advise keeping your use of credit at no more "
        "than 30% of your total credit limit, and Experian notes 30% is where utilization starts to have a more pronounced "
        "negative effect. Lower can be better: myFICO reports that people with 850 FICO Scores have an average overall "
        "utilization rate around 4.1%. Use 30% as a ceiling and 10% or less as a stronger target.",
    ),
    (
        "Does overall utilization or each card's utilization matter?",
        "Both. myFICO says FICO Scores consider your overall utilization rate and the highest utilization rate on individual "
        "revolving accounts. A single maxed-out card can hurt your score even when your overall ratio looks fine, which is why "
        "this calculator shows a per-card breakdown and a payment plan that brings every card under your target.",
    ),
    (
        "When should I pay to lower the ratio that gets reported?",
        "Card issuers generally report your balance to the credit bureaus around the statement closing date, not your due date. "
        "Paying part of the balance before the statement closes can lower the balance that is reported without paying interest. "
        "Check your issuer's statement date and confirm the balance reported on your free credit reports.",
    ),
    (
        "Does closing a credit card improve my utilization?",
        "Usually it does the opposite. Closing a card removes its credit limit from your total available credit, so the same "
        "balance becomes a higher percentage of a smaller limit. Closed revolving accounts that still have a balance also "
        "stay in the utilization calculation until the balance is reported as $0. Keep old cards open if there is no annual "
        "fee and you can manage your spending.",
    ),
    (
        "Does this calculator predict my credit score?",
        "No. It only estimates credit utilization from the numbers you type. Credit scores also weigh payment history, account "
        "age, credit mix and new applications, and scoring models differ (FICO, VantageScore and older models). "
        "For your actual reports and scores, use the free weekly reports at AnnualCreditReport.com and your card issuer's "
        "score dashboard.",
    ),
]

# ---------------------------------------------------------------------------
# Shared JSON-LD helpers
# ---------------------------------------------------------------------------

def _faq_jsonld(faqs):
    return {
        "@type": "FAQPage",
        "mainEntity": [
            {
                "@type": "Question",
                "name": q,
                "acceptedAnswer": {"@type": "Answer", "text": a},
            }
            for q, a in faqs
        ],
    }


def _breadcrumb_ld(base: str, items):
    return {
        "@type": "BreadcrumbList",
        "itemListElement": [
            {"@type": "ListItem", "position": i + 1, "name": name, "item": base + path}
            for i, (name, path) in enumerate(items)
        ],
    }


def _faq_html(faqs):
    return "\n".join(f"<h3>{q}</h3>\n<p>{a}</p>" for q, a in faqs)


# ---------------------------------------------------------------------------
# Hub: /calculators/
# ---------------------------------------------------------------------------

def _hub_main(in_article_ad_html: str) -> str:
    tiles = (
        '<div class="hub-grid">'
        '<a class="calc-tile" href="/calculators/compound-interest/">'
        '<span class="calc-tile-icon" aria-hidden="true">$</span>'
        '<span class="calc-tile-kicker">CALCULATOR 01 · SAVINGS</span>'
        '<strong class="calc-tile-title">High-Yield Savings &amp; Compound Interest Calculator</strong>'
        '<span class="calc-tile-desc">Enter a starting deposit, a monthly contribution and an APY to see your '
        'ending balance, total interest earned, a year-by-year breakdown and a growth chart. '
        'Monthly, daily or annual compounding.</span>'
        '<span class="calc-tile-more">Open the calculator <span aria-hidden="true">→</span></span>'
        '</a>'
        '<a class="calc-tile" href="/calculators/credit-utilization/">'
        '<span class="calc-tile-icon" aria-hidden="true">%</span>'
        '<span class="calc-tile-kicker">CALCULATOR 02 · CREDIT</span>'
        '<strong class="calc-tile-title">Credit Utilization Calculator</strong>'
        '<span class="calc-tile-desc">Enter up to three card balances and limits to see your overall and per-card '
        'credit utilization, the payment needed to reach a 10% or 30% target and which card to pay first.</span>'
        '<span class="calc-tile-more">Open the calculator <span aria-hidden="true">→</span></span>'
        '</a>'
        '</div>'
    )
    main = (
        '<section class="page-head wrap">\n'
        '  <nav class="breadcrumb" aria-label="Breadcrumb"><a href="/">Home</a><span aria-hidden="true">›</span><span>Calculators</span></nav>\n'
        '  <p class="eyebrow">FREE CALCULATORS</p>\n'
        '  <h1>Free Calculators</h1>\n'
        '  <p class="lede">Practical money tools that run entirely in your browser. '
        'Nothing you type is sent to a server — every calculation happens on this page.</p>\n'
        '</section>\n'
        '<section class="section wrap" aria-label="Calculator list">\n'
        f'  {tiles}\n'
        '</section>\n'
        f'{in_article_ad_html}\n'
        '<section class="section wrap">\n'
        '  <div class="calc-guide prose">\n'
        '    <h2>How these calculators work</h2>\n'
        '    <p>Every tool in this section is a free, client-side calculator: the numbers you type stay in your browser '
        'and are never uploaded or stored. The <a href="/calculators/compound-interest/">High-Yield Savings &amp; Compound '
        'Interest Calculator</a> uses the standard compound-interest formula with monthly contributions — '
        'Balance = P × (1 + r ÷ n)<sup>n×t</sup> plus the future value of your monthly deposits — and shows the '
        'effective APY for the compounding frequency you choose.</p>\n'
        '    <p>The results are estimates for learning and planning. Rates change, and taxes and fees are not included. '
        'Before you open or switch an account, check the bank\'s current rate sheet and the official sources linked on '
        'each calculator page.</p>\n'
        '    <p>The <a href="/calculators/credit-utilization/">Credit Utilization Calculator</a> uses the standard '
        'balance ÷ limit × 100 formula that FICO and VantageScore use, shows overall and per-card ratios, and estimates '
        'how much to pay to reach a target such as 30% or 10%. It does not predict a credit score.</p>\n'
        '    <h2>Related reading</h2>\n'
        '    <ul>\n'
        '      <li><a href="/posts/how-credit-utilization-affects-your-score/">How Credit Utilization Affects Your Credit Score and Why 30 Percent Is a Guideline</a></li>\n'
        '      <li><a href="/posts/how-to-improve-credit-score-before-applying-for-loan/">How to Improve Your Credit Score Before Applying for a Loan</a></li>\n'
        '      <li><a href="/posts/best-high-yield-savings-accounts-2027/">Best High-Yield Savings Accounts and Everyday Money Moves for 2027</a></li>\n'
        '      <li><a href="/posts/2027-tax-bracket-changes/">2027 Tax Bracket Changes and How Much You Will Actually Pay</a></li>\n'
        '      <li><a href="/posts/cut-monthly-subscriptions-save-100/">How to Cut Monthly Subscriptions and Save $100+ a Month</a></li>\n'
        '      <li><a href="/posts/find-unclaimed-money-refunds-owed-2026/">How to Find Unclaimed Money and Refunds Owed to You in 2026</a></li>\n'
        '    </ul>\n'
        '  </div>\n'
        '</section>'
    )
    return main


# ---------------------------------------------------------------------------
# Calculator: /calculators/compound-interest/
# ---------------------------------------------------------------------------

def _compound_main(site: dict, in_article_ad_html: str) -> str:
    r = calc_compound()  # default example pre-rendered for no-JS / first paint

    contrib_note = "Initial deposit + 120 monthly deposits"
    interest_note = _pct(r["interestToContributions"], 1) + " of your contributions"
    apy_text = _pct(r["effectiveApy"], 2)
    apy_note = f"From {r['apy']:.2f}% compounded {r['frequencyLabel'].lower()}"
    share_text = _pct(r["interestShare"], 1)
    rows_html = _yearly_rows_html(r)
    foot_html = _yearly_foot_html(r)
    chart_html = _chart_svg(r, 640)

    return f'''<section class="page-head wrap">
  <nav class="breadcrumb" aria-label="Breadcrumb"><a href="/">Home</a><span aria-hidden="true">›</span><a href="/calculators/">Calculators</a><span aria-hidden="true">›</span><span>Compound Interest Calculator</span></nav>
  <p class="eyebrow">FREE CALCULATOR · SAVINGS</p>
  <h1>High-Yield Savings &amp; Compound Interest Calculator</h1>
  <p class="lede">See how your savings could grow with monthly deposits and compound interest. Enter a starting balance, a monthly contribution and an APY to get your <strong>ending balance</strong>, <strong>total interest earned</strong> and a <strong>year-by-year breakdown</strong>.</p>
  <p class="count">Free · no sign-up · everything is calculated in this browser — nothing you type is sent to a server</p>
</section>

<section class="section wrap calc-layout" aria-label="Compound interest calculator">
  <div class="calc-card">
    <h2>Your savings plan</h2>
    <p class="calc-card-sub">Adjust any value — the results update as you type.</p>
    <form class="calc-form" id="ci-form" novalidate>
      <div class="form-row">
        <div class="field">
          <label class="calc-label" for="ci-initial">Initial Deposit ($)</label>
          <div class="input-wrap">
            <input id="ci-initial" name="initial" type="text" inputmode="decimal" autocomplete="off" value="10,000" aria-describedby="ci-initial-help">
            <span class="unit">USD</span>
          </div>
          <p class="field-help" id="ci-initial-help">What you put in on day one. Enter 0 to start from nothing.</p>
        </div>
        <div class="field">
          <label class="calc-label" for="ci-monthly">Monthly Contribution ($)</label>
          <div class="input-wrap">
            <input id="ci-monthly" name="monthly" type="text" inputmode="decimal" autocomplete="off" value="500" aria-describedby="ci-monthly-help">
            <span class="unit">USD</span>
          </div>
          <p class="field-help" id="ci-monthly-help">Added at the end of each month. Enter 0 if you only have a lump sum.</p>
        </div>
      </div>

      <div class="form-row">
        <div class="field">
          <label class="calc-label" for="ci-apy">Annual APY (%)</label>
          <div class="input-wrap">
            <input id="ci-apy" name="apy" type="text" inputmode="decimal" autocomplete="off" value="4.50" aria-describedby="ci-apy-help">
            <span class="unit">%</span>
          </div>
          <p class="field-help" id="ci-apy-help">The advertised yearly rate, e.g. 4.50. The rate stays fixed for the whole term.</p>
        </div>
        <div class="field">
          <label class="calc-label" for="ci-years">Years (1–40)</label>
          <div class="input-wrap">
            <input id="ci-years" name="years" type="number" inputmode="numeric" autocomplete="off" min="1" max="40" step="1" value="10" aria-describedby="ci-years-help">
            <span class="unit">yrs</span>
          </div>
          <input class="ci-range" id="ci-years-range" type="range" min="1" max="40" step="1" value="10" aria-label="Years slider (1 to 40)">
          <p class="field-help" id="ci-years-help">Drag the slider or type a whole number from 1 to 40.</p>
        </div>
      </div>

      <fieldset class="seg-field">
        <legend class="calc-label">Compounding Frequency</legend>
        <div class="seg seg-3">
          <label class="seg-btn"><input type="radio" name="ci-freq" value="monthly" checked><span>Monthly</span></label>
          <label class="seg-btn"><input type="radio" name="ci-freq" value="daily"><span>Daily</span></label>
          <label class="seg-btn"><input type="radio" name="ci-freq" value="annually"><span>Annually</span></label>
        </div>
        <p class="field-help">How often interest is added to the balance. High-yield savings accounts usually compound daily or monthly.</p>
      </fieldset>

      <div class="calc-actions">
        <button class="btn" type="submit">Calculate</button>
        <button class="btn btn-line" type="button" id="ci-reset">Reset</button>
      </div>
      <p class="calc-error" id="ci-error" role="alert" hidden></p>
    </form>
    <div class="chips ci-presets" id="ci-presets" aria-label="Example presets">
      <button type="button" class="chip" data-preset="starter" data-initial="5000" data-monthly="200" data-apy="4.5" data-years="10" data-freq="monthly">Starter: $5,000 + $200/mo</button>
      <button type="button" class="chip" data-preset="standard" data-initial="10000" data-monthly="500" data-apy="4.5" data-years="10" data-freq="monthly">Steady: $10,000 + $500/mo</button>
      <button type="button" class="chip" data-preset="lump" data-initial="25000" data-monthly="0" data-apy="4.5" data-years="10" data-freq="monthly">Lump sum: $25,000</button>
    </div>
  </div>

  <div class="calc-card result-card" aria-live="polite" aria-atomic="false">
    <p class="calc-kicker" id="ci-kicker">Estimated balance after 10 years</p>
    <p class="calc-big" id="ci-ending">{_usd(r["endingBalance"])}</p>
    <p class="calc-sub" id="ci-sub">{_describe_plan(r)}</p>
    <div class="calc-facts calc-facts-2">
      <div><span>Total contributions</span><strong id="ci-fact-contrib">{_usd(r["totalContributions"])}</strong><small id="ci-fact-contrib-note">{contrib_note}</small></div>
      <div><span>Total interest earned</span><strong id="ci-fact-interest">{_usd(r["totalInterest"])}</strong><small id="ci-fact-interest-note">{interest_note}</small></div>
      <div><span>Effective APY</span><strong id="ci-fact-apy">{apy_text}</strong><small id="ci-fact-apy-note">{apy_note}</small></div>
      <div><span>Interest share of balance</span><strong id="ci-fact-share">{share_text}</strong><small>Share of the ending balance that is interest</small></div>
    </div>
    <div class="ci-chart-head">
      <p class="ci-chart-title">Growth by year</p>
      <div class="ci-legend"><span><i class="ci-key ci-key-contrib"></i>Contributions</span><span><i class="ci-key ci-key-interest"></i>Interest earned</span></div>
    </div>
    <div class="ci-chart" id="ci-chart" role="img" aria-label="Stacked bar chart of estimated balance by year: contributions in dark blue, interest in gold. After 10 years the balance is {_usd(r["endingBalance"])}, of which {_usd(r["totalInterest"])} is interest. See the year-by-year table below.">{chart_html}</div>
    <p class="calc-note" id="ci-note">{_build_note(r)}</p>
    <p class="calc-disclaimer">{DISCLAIMER}</p>
    <noscript><p class="calc-disclaimer">JavaScript is off, so the figures above show the default example: $10,000 initial deposit, $500 a month, 4.50% APY for 10 years, compounded monthly.</p></noscript>
  </div>
</section>

{in_article_ad_html}

<section class="section wrap" aria-labelledby="ci-yearly-title">
  <div class="section-head"><h2 id="ci-yearly-title">Year-by-year breakdown</h2></div>
  <div class="table-wrap calc-table-wrap">
    <table class="calc-table">
      <caption class="sr-only">Year-by-year balance, contributions and interest for the current inputs</caption>
      <thead>
        <tr><th scope="col">Year</th><th scope="col" class="num">Starting balance</th><th scope="col" class="num">Contributions</th><th scope="col" class="num">Interest earned</th><th scope="col" class="num">Ending balance</th></tr>
      </thead>
      <tbody id="ci-yearly">{rows_html}</tbody>
      <tfoot id="ci-yearly-foot">{foot_html}</tfoot>
    </table>
  </div>
  <p class="calc-count" id="ci-yearly-note">Example shown for $10,000 initial deposit, $500 a month, 4.50% APY for 10 years, compounded monthly. Contributions are added at the end of each month.</p>
</section>

<section class="section wrap">
  <div class="calc-guide">
    <h2>How to use the calculator</h2>
    <ol>
      <li><strong>Initial deposit</strong> — what you put in on day one. Enter 0 if you are starting from nothing.</li>
      <li><strong>Monthly contribution</strong> — what you add at the end of every month. Enter 0 for a one-time lump sum.</li>
      <li><strong>Annual APY</strong> — the yearly rate the account pays. An account listed at 4.50% APY goes in as 4.50.</li>
      <li><strong>Years</strong> — how long the money stays in the account, from 1 to 40 years.</li>
      <li><strong>Compounding frequency</strong> — how often interest is added to the balance: monthly, daily or annually.</li>
    </ol>
    <p>The calculator updates as you type. You get an <strong>ending balance</strong>, the <strong>total you contributed</strong>, the <strong>interest earned</strong>, the <strong>effective APY</strong> for the frequency you picked, a growth chart and a year-by-year table. Everything is calculated in your browser — nothing you type is sent to a server or stored.</p>

    <h2>What the results mean</h2>
    <ul>
      <li><strong>Ending balance</strong> — what the account is worth at the end of the term, including all interest.</li>
      <li><strong>Total contributions</strong> — your initial deposit plus every monthly contribution (monthly contribution × 12 × years).</li>
      <li><strong>Total interest earned</strong> — the ending balance minus total contributions. This is the money compounding added.</li>
      <li><strong>Effective APY</strong> — the yearly yield after the rate you entered is compounded at the frequency you picked: (1 + r ÷ n)<sup>n</sup> − 1.</li>
    </ul>
    <p>With the default example — <strong>$10,000 to start, $500 a month, 4.50% APY for 10 years, compounded monthly</strong> — you contribute $70,000 in total and end with <strong>$91,268.96</strong>. Of that, $21,268.96 is interest earned.</p>

    <h2>The compound interest formula</h2>
    <p>For a starting balance plus regular monthly deposits, the ending balance is the sum of two parts: the initial deposit growing on its own, and each monthly deposit growing for the time it stays in the account.</p>
    <div class="calc-formula">Balance = P × (1 + r ÷ n)<sup>n×t</sup> + C × [ (1 + r ÷ n)<sup>(n÷12)×12×t</sup> − 1 ] ÷ [ (1 + r ÷ n)<sup>n÷12</sup> − 1 ]</div>
    <p>P = initial deposit · C = monthly contribution (added at the end of each month) · r = annual rate as a decimal · n = compounding periods per year (12 monthly, 365 daily, 1 annually) · t = years.</p>
    <p>For example, $10,000 at 4.50% compounded monthly grows to $15,669.93 in 10 years with no contributions. Adding $500 at the end of each month brings the total to $91,268.96.</p>

    <h2>Monthly vs. daily vs. annual compounding</h2>
    <p>More frequent compounding means interest starts earning interest sooner, so the same rate produces a slightly higher ending balance. For the default example ($10,000 plus $500 a month at 4.50% for 10 years):</p>
    <div class="table-wrap">
      <table>
        <thead><tr><th>Compounding</th><th>Periods per year</th><th>Rate per period</th><th>Effective APY</th><th>Ending balance</th><th>Interest earned</th></tr></thead>
        <tbody>
          <tr><td>Monthly</td><td>12</td><td>0.375%</td><td>4.59%</td><td>$91,268.96</td><td>$21,268.96</td></tr>
          <tr><td>Daily</td><td>365</td><td>0.0123%</td><td>4.60%</td><td>$91,314.54</td><td>$21,314.54</td></tr>
          <tr><td>Annually</td><td>1</td><td>4.50%</td><td>4.50%</td><td>$90,767.53</td><td>$20,767.53</td></tr>
        </tbody>
      </table>
    </div>
    <p>Daily compounding adds only $45.58 over monthly compounding on a balance of about $91,000 — almost all of the growth comes from the rate, the time and your monthly deposits. The gap widens with a higher rate and a longer term, but the frequency is worth checking mainly when two accounts advertise the same nominal rate.</p>

    <h2>APY vs. interest rate: which number do I enter?</h2>
    <p><strong>APY (annual percentage yield)</strong> is the yearly return after compounding is included. The interest rate (sometimes called the nominal or stated rate) is the rate before compounding. Banks and credit unions must quote APY on savings accounts, so the APY on the bank's page is the number to compare.</p>
    <p>This calculator applies the rate you enter <em>before</em> compounding it at the frequency you choose — the same formula used by Bankrate's compound interest calculator. That is why the effective APY in the results can be a little higher than the number you typed: 4.50% compounded monthly works out to 4.59% effective. If you want the result to match an advertised APY to the cent, choose <strong>Annually</strong>, or enter the account's nominal rate with the compounding schedule from its rate sheet.</p>

    <h2>How much do monthly contributions add?</h2>
    <p>Regular deposits usually matter more than a slightly higher rate. Here is what different plans produce at 4.50%, compounded monthly:</p>
    <div class="table-wrap">
      <table>
        <thead><tr><th>Plan</th><th>Total contributed</th><th>Interest earned</th><th>Ending balance</th></tr></thead>
        <tbody>
          <tr><td>$10,000 lump sum, no monthly deposits (10 years)</td><td>$10,000.00</td><td>$5,669.93</td><td>$15,669.93</td></tr>
          <tr><td>$500 a month, no initial deposit (10 years)</td><td>$60,000.00</td><td>$15,599.04</td><td>$75,599.04</td></tr>
          <tr><td>$10,000 + $500 a month (10 years)</td><td>$70,000.00</td><td>$21,268.96</td><td>$91,268.96</td></tr>
          <tr><td>$10,000 + $500 a month (20 years)</td><td>$130,000.00</td><td>$88,616.85</td><td>$218,616.85</td></tr>
        </tbody>
      </table>
    </div>
    <p>Time is the biggest lever: the same $500 monthly deposit over 20 years instead of 10 turns $10,000 into $218,616.85, and the interest ($88,616.85) becomes larger than the $130,000 you put in. Drag the years slider to try your own timeline.</p>

    <h2>What APY is realistic for a high-yield savings account?</h2>
    <p>As of December 24–25, 2026, online high-yield savings accounts were listed at roughly <strong>4.25%–4.60% APY</strong>, while the FDIC national average savings rate was <strong>0.43% APY</strong> (December 21, 2026). On $10,000 that is about $425–$460 a year at a top online rate versus about $43 at the national average. Rates are variable and can change at any time, so treat any APY you enter as a scenario, not a promise. See our guide to the <a href="/posts/best-high-yield-savings-accounts-2027/">best high-yield savings accounts and everyday money moves for 2027</a> for how to compare accounts, the fine print to check and FDIC coverage.</p>

    <h2>What the estimate leaves out</h2>
    <ul>
      <li><strong>Taxes.</strong> Interest is taxable as ordinary income in the year it is paid, and banks send Form 1099-INT when you earn $10 or more in interest. Tax brackets change what you keep — see <a href="/posts/2027-tax-bracket-changes/">2027 tax bracket changes</a>.</li>
      <li><strong>Fees.</strong> Monthly maintenance fees, minimum-balance fees or early-closing fees reduce the real return.</li>
      <li><strong>Changing rates.</strong> A savings APY is variable. This calculator holds your rate fixed for the whole term.</li>
      <li><strong>Withdrawals.</strong> The estimate assumes the money stays in the account and no interest is withdrawn.</li>
    </ul>

    <h2>Tips to make the most of a high-yield savings account</h2>
    <ul>
      <li><strong>Check FDIC insurance.</strong> The standard limit is $250,000 per depositor, per insured bank, per ownership category. Credit unions have the same coverage through the NCUA.</li>
      <li><strong>Automate the monthly transfer.</strong> A $500 automatic transfer is easier to keep up than a year-end lump sum — our <a href="/posts/cut-monthly-subscriptions-save-100/">subscription-cutting guide</a> shows where to find an extra $100 a month, and <a href="/posts/find-unclaimed-money-refunds-owed-2026/">unclaimed money and refunds</a> may be waiting for you.</li>
      <li><strong>Compare the APY, not the headline.</strong> Look at minimum opening deposits, balance caps, monthly deposit requirements, teaser rates and transfer limits before opening the account.</li>
      <li><strong>Keep the emergency fund first.</strong> One month of expenses in checking and the rest in savings; consider CDs or Treasury bills only for money you will not need for a while.</li>
      <li><strong>Review the rate twice a year.</strong> Banks sometimes cut the rate on existing accounts while advertising a higher one for new customers.</li>
    </ul>

    <h2>Frequently asked questions</h2>
    {_faq_html(COMPOUND_FAQ)}

    <div class="sources">
      <h2>Official sources</h2>
      <ul>
        <li><a href="https://www.fdic.gov/national-rates-and-rate-caps" target="_blank" rel="noopener noreferrer">FDIC — National Rates and Rate Caps (December 2026)</a></li>
        <li><a href="https://www.fdic.gov/resources/deposit-insurance/brochures/deposits-at-a-glance" target="_blank" rel="noopener noreferrer">FDIC — Deposit Insurance at a Glance</a></li>
        <li><a href="https://www.consumerfinance.gov/ask-cfpb/what-is-the-difference-between-a-rate-and-a-yield-en-1945/" target="_blank" rel="noopener noreferrer">CFPB — What is the difference between a rate and a yield?</a></li>
        <li><a href="https://www.investor.gov/financial-tools-calculators/calculators/compound-interest-calculator" target="_blank" rel="noopener noreferrer">Investor.gov (U.S. SEC) — Compound Interest Calculator</a></li>
        <li><a href="https://www.irs.gov/taxtopics/tc403" target="_blank" rel="noopener noreferrer">IRS — Topic No. 403, Interest Received</a></li>
      </ul>
    </div>
    <p class="calc-count">Last reviewed: December 27, 2026 · General information only — not financial, tax or legal advice. Rates and rules can change.</p>
  </div>
</section>

<script src="/assets/calculators/compound-interest.js" defer></script>'''


# ---------------------------------------------------------------------------
# Assembly: called from build.py
# ---------------------------------------------------------------------------

# ---------------------------------------------------------------------------
# Calculator: /calculators/credit-utilization/
# ---------------------------------------------------------------------------

def _credit_util_main(site: dict, in_article_ad_html: str) -> str:
    return f'''<section class="page-head wrap">
  <nav class="breadcrumb" aria-label="Breadcrumb"><a href="/">Home</a><span aria-hidden="true">›</span><a href="/calculators/">Calculators</a><span aria-hidden="true">›</span><span>Credit Utilization Calculator</span></nav>
  <p class="eyebrow">FREE CALCULATOR · CREDIT</p>
  <h1>Credit Utilization Calculator: Pay Down to Your Target Ratio</h1>
  <p class="lede">Enter each card's balance and credit limit to see your <strong>overall and per-card credit utilization</strong>, the <strong>payment needed to reach a target ratio</strong> like 10% or 30%, and which card to pay first. Everything runs in your browser — nothing you type is sent to a server.</p>
  <p class="count">Free · no sign-up · based on the standard balance ÷ limit × 100 formula used by FICO and VantageScore</p>
</section>

<section class="section wrap calc-layout" aria-label="Credit utilization calculator">
  <div class="calc-card">
    <h2>Your cards</h2>
    <p class="calc-card-sub">Use the balances and limits from your latest statements. Leave a card empty if you have fewer than three.</p>
    <form class="calc-form" id="cu-form" novalidate>
      <div class="form-row">
        <div class="field">
          <label class="calc-label" for="cu-bal-1">Card 1 balance ($)</label>
          <div class="input-wrap"><input id="cu-bal-1" name="bal1" type="text" inputmode="decimal" autocomplete="off" value="5,000"></div>
        </div>
        <div class="field">
          <label class="calc-label" for="cu-lim-1">Card 1 credit limit ($)</label>
          <div class="input-wrap"><input id="cu-lim-1" name="lim1" type="text" inputmode="decimal" autocomplete="off" value="10,000"></div>
        </div>
      </div>
      <div class="form-row">
        <div class="field">
          <label class="calc-label" for="cu-bal-2">Card 2 balance ($)</label>
          <div class="input-wrap"><input id="cu-bal-2" name="bal2" type="text" inputmode="decimal" autocomplete="off" value="3,000"></div>
        </div>
        <div class="field">
          <label class="calc-label" for="cu-lim-2">Card 2 credit limit ($)</label>
          <div class="input-wrap"><input id="cu-lim-2" name="lim2" type="text" inputmode="decimal" autocomplete="off" value="6,000"></div>
        </div>
      </div>
      <div class="form-row">
        <div class="field">
          <label class="calc-label" for="cu-bal-3">Card 3 balance ($) <span class="opt">optional</span></label>
          <div class="input-wrap"><input id="cu-bal-3" name="bal3" type="text" inputmode="decimal" autocomplete="off" value="1,000"></div>
        </div>
        <div class="field">
          <label class="calc-label" for="cu-lim-3">Card 3 credit limit ($) <span class="opt">optional</span></label>
          <div class="input-wrap"><input id="cu-lim-3" name="lim3" type="text" inputmode="decimal" autocomplete="off" value="4,000"></div>
        </div>
      </div>

      <div class="field">
        <label class="calc-label" for="cu-target">Target utilization (%)</label>
        <div class="input-wrap">
          <input id="cu-target" name="target" type="text" inputmode="decimal" autocomplete="off" value="30" aria-describedby="cu-target-help">
          <span class="unit">%</span>
        </div>
        <div class="chips" id="cu-target-chips" aria-label="Quick target choices">
          <button type="button" class="chip" data-target="10">10% (excellent)</button>
          <button type="button" class="chip" data-target="20">20%</button>
          <button type="button" class="chip" data-target="30">30% (common guideline)</button>
        </div>
        <p class="field-help" id="cu-target-help">30% is the common guideline; 10% or less is a stronger target. Pick any number from 1 to 100.</p>
      </div>

      <div class="calc-actions">
        <button class="btn" type="submit">Calculate</button>
        <button class="btn btn-line" type="button" id="cu-reset">Reset</button>
      </div>
      <p class="calc-error" id="cu-error" role="alert" hidden></p>
    </form>
  </div>

  <div class="calc-card result-card" aria-live="polite" aria-atomic="false">
    <p class="calc-kicker">Your overall credit utilization</p>
    <p class="calc-big" id="cu-big">45.0%</p>
    <p class="calc-sub" id="cu-sub">$9,000 in balances ÷ $20,000 in credit limits · High (30–49.9%) · above your 30% target</p>
    <div class="calc-facts calc-facts-2" id="cu-facts">
      <div><span>Balance allowed at target</span><strong id="cu-target-bal">$6,000</strong><small id="cu-target-sub">Total balance allowed at 30% utilization</small></div>
      <div><span>Payment to reach target overall</span><strong id="cu-pay">$3,000</strong><small id="cu-pay-sub">Pay this much to bring overall utilization to 30%</small></div>
      <div><span>Payment to bring every card under target</span><strong id="cu-pay-all">$3,200</strong><small id="cu-pay-all-sub">Pay this much to bring every card under 30%</small></div>
      <div><span>Highest single card</span><strong id="cu-highest">50.0%</strong><small id="cu-highest-sub">Card 1 · $5,000 of $10,000</small></div>
    </div>
    <p class="calc-note" id="cu-note">To reach 30% without paying down balances, you would need about $10,000 more total credit limit. Or pay down $3,000 — paying $3,200 also brings every individual card to 30% or less.</p>
    <div class="table-wrap calc-table-wrap">
      <table class="calc-table">
        <caption class="sr-only">Per-card credit utilization breakdown</caption>
        <thead>
          <tr><th scope="col">Card</th><th scope="col" class="num">Balance</th><th scope="col" class="num">Limit</th><th scope="col" class="num">Utilization</th><th scope="col">Level</th><th scope="col" class="num">Pay to hit target</th></tr>
        </thead>
        <tbody id="cu-rows">
          <tr><th scope="row">Card 1</th><td class="num">$5,000</td><td class="num">$10,000</td><td class="num">50.0%</td><td>Very high (50%+)</td><td class="num">$2,000</td></tr>
          <tr><th scope="row">Card 2</th><td class="num">$3,000</td><td class="num">$6,000</td><td class="num">50.0%</td><td>Very high (50%+)</td><td class="num">$1,200</td></tr>
          <tr><th scope="row">Card 3</th><td class="num">$1,000</td><td class="num">$4,000</td><td class="num">25.0%</td><td>Moderate (10–29.9%)</td><td class="num">$0</td></tr>
        </tbody>
      </table>
    </div>
    <p class="calc-disclaimer">※ Estimate for educational purposes only. This is not a credit score prediction or financial advice. Scoring models use balances and limits from your credit reports, which may differ from your statements. Credit utilization is one factor among many.</p>
    <noscript><p class="calc-disclaimer">JavaScript is off, so the numbers above are the example ($5,000/$10,000, $3,000/$6,000, $1,000/$4,000 at a 30% target). Turn on JavaScript to calculate your own ratio.</p></noscript>
  </div>
</section>

{in_article_ad_html}

<section class="section wrap">
  <div class="calc-guide">
    <h2>How credit utilization works</h2>
    <p>Your credit utilization rate (also called your utilization ratio) is the share of your available revolving credit that you are using. Add up your revolving balances, add up your limits, and divide: <strong>utilization = total balance ÷ total credit limit × 100</strong>. On a $20,000 total limit, a $9,000 balance is 45% utilization; paying $3,000 drops it to 30%.</p>
    <p>FICO scores call this category <strong>Amounts Owed</strong>, and myFICO says it can affect about 30% of a typical person's FICO Score. FICO looks at your <strong>overall utilization</strong> and also the <strong>highest utilization on any single revolving account</strong> — which is why one nearly maxed-out card can drag down a score even when the total looks fine. And myFICO notes that a low utilization rate (not necessarily 0%) may be better than none, so people with 850 scores average around 4.1% overall utilization.</p>

    <h2>What is included in the calculation</h2>
    <ul>
      <li><strong>Credit cards</strong> — the most common revolving accounts, including cards where you are an authorized user.</li>
      <li><strong>Personal lines of credit and HELOCs</strong> — other revolving accounts reported to the bureaus.</li>
      <li><strong>Closed revolving accounts with a balance</strong> — they stay in the calculation until the balance is reported as $0.</li>
      <li><strong>Not included</strong> — charge cards that are reported as open accounts, installment loans such as auto loans and student loans, and mortgage balances.</li>
    </ul>

    <h2>How to lower your utilization before your next statement</h2>
    <ol>
      <li><strong>Pay down the highest-utilization card first.</strong> A single card at 50% can weigh more than several cards at 20%, and the table above shows how much each card needs to reach your target.</li>
      <li><strong>Pay before the statement closing date.</strong> Issuers generally report your balance on the statement closing date, not the due date. A payment posted before that date can lower the reported balance without extra interest.</li>
      <li><strong>Ask for a credit limit increase.</strong> A higher limit lowers the ratio without a payment — but only if you do not spend the new room.</li>
      <li><strong>Do not close old cards.</strong> Closing a paid-off card removes its limit from your total and raises your utilization ratio.</li>
      <li><strong>Keep paying on time.</strong> Payment history is the single biggest scoring factor, and a late payment can hurt more than utilization.</li>
    </ol>

    <h2>What this calculator does not do</h2>
    <p>It does not predict your credit score or tell you whether you will be approved for credit. Scoring models differ (FICO, VantageScore, older versions, and trended models like FICO 10T), and creditors report balances at different times. Use it as a planning tool, then check your free weekly reports at AnnualCreditReport.com and the score shown by your card issuer.</p>

    <h2>Frequently asked questions</h2>
    {_faq_html(CREDIT_FAQ)}

    <div class="sources">
      <h2>Sources</h2>
      <ul>
        <li><a href="https://www.myfico.com/credit-education/blog/accounts-credit-utilization-ratio" target="_blank" rel="noopener noreferrer">myFICO — Credit Utilization Ratio: How It Affects Scores</a></li>
        <li><a href="https://www.consumerfinance.gov/consumer-tools/credit-reports-and-scores/understand-your-credit-score/" target="_blank" rel="noopener noreferrer">Consumer Financial Protection Bureau (CFPB) — Understand your credit score</a></li>
        <li><a href="https://www.experian.com/blogs/ask-experian/credit-education/score-basics/credit-utilization-rate/" target="_blank" rel="noopener noreferrer">Experian — What Is a Credit Utilization Rate?</a></li>
        <li><a href="https://www.consumerfinance.gov/archive/blog/credit-score-myths-might-be-holding-you-back-improving-your-credit/" target="_blank" rel="noopener noreferrer">CFPB — Credit score myths that might be holding you back</a></li>
      </ul>
    </div>
    <p class="calc-count">Last updated 2027-01-01 · General information only, not financial advice. Confirm your reported balances and limits on your free credit reports.</p>
  </div>
</section>

<script src="/assets/calculators/credit-utilization.js?v=20270101" defer></script>'''


def calculator_pages(site: dict, base: str, head_block, page_shell, in_article_ad, esc):
    """Return (list[(relpath, html)], list[(loc, lastmod, changefreq, priority)])."""
    client = site["adsense_client"]
    ad_html = in_article_ad(client)
    pages_out = []
    sitemap = []

    # ---- hub /calculators/ ----
    hub_url = f"{base}/calculators/"
    hub_ld = [
        {
            "@type": "CollectionPage",
            "name": f'Free Calculators — {site["name"]}',
            "url": hub_url,
            "description": "Free browser-based calculators from World Daily Brief: a high-yield savings and compound interest calculator and a credit utilization calculator.",
            "inLanguage": "en-US",
            "isPartOf": {"@type": "WebSite", "name": site["name"], "url": base + "/"},
        },
        {
            "@type": "ItemList",
            "itemListElement": [
                {"@type": "ListItem", "position": 1, "name": "High-Yield Savings & Compound Interest Calculator",
                 "url": f"{base}/calculators/compound-interest/"},
                {"@type": "ListItem", "position": 2, "name": "Credit Utilization Calculator",
                 "url": f"{base}/calculators/credit-utilization/"},
            ],
        },
        _breadcrumb_ld(base, [("Home", "/"), ("Calculators", "/calculators/")]),
    ]
    hub_head = head_block(
        site,
        title=f'Free Calculators — Savings & Credit Utilization | {site["name"]}',
        description="Free browser-based calculators from World Daily Brief: a high-yield savings and compound interest calculator, and a credit utilization calculator that shows overall and per-card ratios plus the payment needed to reach a 30% or 10% target.",
        canonical=hub_url,
        og_type="website",
        og_image="/assets/images/og-default.jpg",
        jsonld=hub_ld,
    )
    pages_out.append(("calculators/index.html",
                      page_shell(site, head_html=hub_head, active="calculators", main_html=_hub_main(ad_html))))
    sitemap.append((hub_url, CALC_LASTMOD, "weekly", "0.9"))

    # ---- High-Yield Savings & Compound Interest Calculator ----
    ci_url = f"{base}/calculators/compound-interest/"
    ci_ld = [
        {
            "@type": "WebApplication",
            "name": "High-Yield Savings & Compound Interest Calculator",
            "url": ci_url,
            "applicationCategory": "FinanceApplication",
            "operatingSystem": "Any (web browser)",
            "browserRequirements": "JavaScript",
            "inLanguage": "en-US",
            "isAccessibleForFree": True,
            "offers": {"@type": "Offer", "price": "0", "priceCurrency": "USD"},
            "description": "Calculate the ending balance, total contributions and total interest earned on a high-yield savings account. Enter an initial deposit, monthly contribution, annual APY, 1–40 years and monthly, daily or annual compounding for a year-by-year breakdown and growth chart.",
            "publisher": {"@type": "Organization", "name": site["name"], "url": base + "/"},
        },
        _breadcrumb_ld(base, [
            ("Home", "/"),
            ("Calculators", "/calculators/"),
            ("Compound Interest Calculator", "/calculators/compound-interest/"),
        ]),
        _faq_jsonld(COMPOUND_FAQ),
    ]
    ci_head = head_block(
        site,
        title=f'High-Yield Savings & Compound Interest Calculator (2027) | {site["name"]}',
        description="Free high-yield savings calculator: enter a deposit, monthly contribution and APY to see your ending balance, total interest earned, a year-by-year table and a growth chart. Monthly, daily or annual compounding.",
        canonical=ci_url,
        og_type="website",
        og_image="/assets/images/og-default.jpg",
        jsonld=ci_ld,
    )
    pages_out.append(("calculators/compound-interest/index.html",
                      page_shell(site, head_html=ci_head, active="calculators", main_html=_compound_main(site, ad_html))))
    sitemap.append((ci_url, CALC_LASTMOD, "weekly", "0.9"))

    # ---- Credit Utilization Calculator /calculators/credit-utilization/ ----
    cu_url = f"{base}/calculators/credit-utilization/"
    cu_ld = [
        {
            "@type": "WebApplication",
            "name": "Credit Utilization Calculator (2027)",
            "url": cu_url,
            "applicationCategory": "FinanceApplication",
            "operatingSystem": "Any (web browser)",
            "browserRequirements": "JavaScript",
            "inLanguage": "en-US",
            "isAccessibleForFree": True,
            "offers": {"@type": "Offer", "price": "0", "priceCurrency": "USD"},
            "description": "Enter up to three credit card balances and limits to calculate overall and per-card credit utilization, the payment needed to reach a target ratio such as 30% or 10%, and how much extra credit limit would be needed.",
            "publisher": {"@type": "Organization", "name": site["name"], "url": base + "/"},
        },
        _breadcrumb_ld(base, [
            ("Home", "/"),
            ("Calculators", "/calculators/"),
            ("Credit Utilization Calculator", "/calculators/credit-utilization/"),
        ]),
        _faq_jsonld(CREDIT_FAQ),
    ]
    cu_head = head_block(
        site,
        title=f'Credit Utilization Calculator (2027 Target Ratio & Paydown) | {site["name"]}',
        description="Free credit utilization calculator: enter card balances and limits to see overall and per-card utilization, the payment needed to reach a 30% or 10% target, and how much extra credit limit would help.",
        canonical=cu_url,
        og_type="website",
        og_image="/assets/images/og-default.jpg",
        jsonld=cu_ld,
    )
    pages_out.append(("calculators/credit-utilization/index.html",
                      page_shell(site, head_html=cu_head, active="calculators", main_html=_credit_util_main(site, ad_html))))
    sitemap.append((cu_url, CALC_LASTMOD, "weekly", "0.9"))

    return pages_out, sitemap


def home_calc_section() -> str:
    """Free calculators section placed near the top of the home page."""
    return (
        '\n<section class="section wrap" aria-labelledby="calc-title">\n'
        '  <div class="section-head"><h2 id="calc-title">Free calculators</h2>'
        '<div class="section-links"><a class="section-more" href="/calculators/">All calculators <span aria-hidden="true">→</span></a></div></div>\n'
        '  <div class="calc-grid">'
        '<a class="calc-tile" href="/calculators/compound-interest/">'
        '<span class="calc-tile-icon" aria-hidden="true">$</span>'
        '<span class="calc-tile-kicker">HIGH-YIELD SAVINGS · 2027</span>'
        '<strong class="calc-tile-title">High-Yield Savings &amp; Compound Interest Calculator</strong>'
        '<span class="calc-tile-desc">See what a deposit and a monthly contribution could grow to at today\'s APY — '
        'ending balance, total interest earned, a year-by-year table and a growth chart.</span>'
        '<span class="calc-tile-more">Open the calculator <span aria-hidden="true">→</span></span>'
        '</a>'
        '<a class="calc-tile" href="/calculators/credit-utilization/">'
        '<span class="calc-tile-icon" aria-hidden="true">%</span>'
        '<span class="calc-tile-kicker">CREDIT CARDS · 30% / 10% TARGET</span>'
        '<strong class="calc-tile-title">Credit Utilization Calculator</strong>'
        '<span class="calc-tile-desc">Enter card balances and limits to see overall and per-card utilization, the payment needed to hit a target ratio and which card to pay first.</span>'
        '<span class="calc-tile-more">Open the calculator <span aria-hidden="true">→</span></span>'
        '</a>'
        '</div>\n'
        '</section>\n'
    )
