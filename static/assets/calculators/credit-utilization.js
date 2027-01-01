/* World Daily Brief — Credit Utilization Calculator (2027)
   - Overall utilization = total revolving balances / total credit limits x 100
   - Per-card utilization = card balance / card limit x 100
   - Target payment = max(0, total balance - total limit x target%)
   - Payment to bring every card under target = sum of max(0, balance - limit x target%) per card
   - Extra limit needed = total balance / target% - total limit (when utilization is above target)
   - Guidance references: myFICO (Amounts Owed ~30% of FICO Score), CFPB (keep use at 30% or less),
     Experian (30% is where utilization starts to have a more pronounced negative effect).
   Everything runs in the browser; nothing typed is uploaded or stored. */
(function (root) {
  'use strict';

  var MAX_CARDS = 3;

  function toNumber(v) {
    if (typeof v === 'number') return isFinite(v) ? v : 0;
    var n = Number(String(v == null ? '' : v).replace(/[^0-9.\-]/g, ''));
    return isFinite(n) ? n : 0;
  }

  function round1(x) { return Math.round(x * 10) / 10; }
  function round2(x) { return Math.round(x * 100) / 100; }

  function statusFor(pct) {
    if (pct === null) return { id: 'none', label: 'No limit entered' };
    if (pct < 10) return { id: 'low', label: 'Low (under 10%)' };
    if (pct < 30) return { id: 'moderate', label: 'Moderate (10–29.9%)' };
    if (pct < 50) return { id: 'high', label: 'High (30–49.9%)' };
    return { id: 'very_high', label: 'Very high (50%+)' };
  }

  function calcUtil(input) {
    input = input || {};
    var balances = input.balances || [];
    var limits = input.limits || [];
    var target = toNumber(input.target);
    if (target < 0) target = 0;
    if (target > 100) target = 100;

    var cards = [];
    var totalBalance = 0, totalLimit = 0;
    for (var i = 0; i < MAX_CARDS; i++) {
      var bal = Math.max(0, toNumber(balances[i]));
      var lim = Math.max(0, toNumber(limits[i]));
      var util = lim > 0 ? (bal / lim) * 100 : null;
      var payToTarget = lim > 0 ? Math.max(0, bal - lim * target / 100) : 0;
      if (lim > 0 || bal > 0) {
        cards.push({
          index: i + 1, balance: bal, limit: lim, utilization: util,
          status: statusFor(util), payToTarget: payToTarget
        });
      }
      totalBalance += bal;
      totalLimit += lim;
    }

    var valid = totalLimit > 0;
    var utilization = valid ? (totalBalance / totalLimit) * 100 : null;
    var targetBalance = valid ? totalLimit * target / 100 : null;
    var payToTargetOverall = valid ? Math.max(0, totalBalance - targetBalance) : 0;
    var payEveryCard = 0;
    cards.forEach(function (c) { payEveryCard += c.payToTarget; });
    var extraLimitNeeded = (valid && utilization > target && target > 0)
      ? Math.max(0, totalBalance / (target / 100) - totalLimit) : 0;

    var highest = null;
    cards.forEach(function (c) {
      if (c.utilization === null) return;
      if (!highest || c.utilization > highest.utilization) highest = c;
    });

    return {
      valid: valid, target: target,
      totalBalance: totalBalance, totalLimit: totalLimit,
      utilization: utilization, utilizationText: valid ? round1(utilization).toFixed(1) + '%' : '—',
      status: statusFor(utilization),
      targetBalance: targetBalance,
      payToTargetOverall: payToTargetOverall,
      payEveryCard: payEveryCard,
      extraLimitNeeded: extraLimitNeeded,
      highest: highest, cards: cards, maxCards: MAX_CARDS
    };
  }

  /* ---------------- DOM ---------------- */
  function usd(n) {
    var r = Math.round(n);
    return '$' + String(r).replace(/\B(?=(\d{3})+(?!\d))/g, ',');
  }
  function usd2(n) {
    var r = Math.round(n * 100) / 100;
    var parts = r.toFixed(2).split('.');
    return '$' + parts[0].replace(/\B(?=(\d{3})+(?!\d))/g, ',') + '.' + parts[1];
  }

  function initDom() {
    var form = document.getElementById('cu-form');
    if (!form) return;
    var targetEl = document.getElementById('cu-target');
    var errEl = document.getElementById('cu-error');

    var outBig = document.getElementById('cu-big');
    var outSub = document.getElementById('cu-sub');
    var outTargetBal = document.getElementById('cu-target-bal');
    var outTargetSub = document.getElementById('cu-target-sub');
    var outPay = document.getElementById('cu-pay');
    var outPaySub = document.getElementById('cu-pay-sub');
    var outPayAll = document.getElementById('cu-pay-all');
    var outPayAllSub = document.getElementById('cu-pay-all-sub');
    var outHighest = document.getElementById('cu-highest');
    var outHighestSub = document.getElementById('cu-highest-sub');
    var outNote = document.getElementById('cu-note');
    var outRows = document.getElementById('cu-rows');
    var outFacts = document.getElementById('cu-facts');

    var balances = [], limits = [];
    for (var i = 1; i <= MAX_CARDS; i++) {
      balances.push(document.getElementById('cu-bal-' + i));
      limits.push(document.getElementById('cu-lim-' + i));
    }

    var useTracked = false;
    var lastResetAt = 0;
    function trackCalc(eventName) {
      try {
        if (typeof gtag === 'function') {
          gtag('event', eventName, { calculator_name: 'credit-utilization', site_sub: 'world' });
        }
      } catch (e) { /* analytics must never break the calculator */ }
    }
    function trackUse() { if (useTracked) return; useTracked = true; trackCalc('calculator_use'); }
    function trackReset() {
      var now = Date.now();
      if (now - lastResetAt < 1000) return;
      lastResetAt = now;
      trackCalc('calculator_reset');
    }

    try {
      var params = new URLSearchParams(root.location ? root.location.search : '');
      if (params.get('target')) targetEl.value = params.get('target');
      for (var p = 1; p <= MAX_CARDS; p++) {
        if (params.get('bal' + p)) balances[p - 1].value = params.get('bal' + p);
        if (params.get('lim' + p)) limits[p - 1].value = params.get('lim' + p);
      }
    } catch (e) { /* ignore */ }

    function readNums() {
      var b = [], l = [];
      for (var k = 0; k < MAX_CARDS; k++) {
        b.push(toNumber(balances[k].value));
        l.push(toNumber(limits[k].value));
      }
      return { balances: b, limits: l, target: toNumber(targetEl.value) };
    }

    function escHtml(s) {
      return String(s == null ? '' : s).replace(/&/g, '&amp;').replace(/</g, '&lt;')
        .replace(/>/g, '&gt;').replace(/"/g, '&quot;');
    }

    function render() {
      var inp = readNums();
      if (inp.target < 1 || inp.target > 100) {
        errEl.hidden = false;
        errEl.textContent = 'Enter a target utilization between 1% and 100%.';
        return null;
      }
      var r = calcUtil(inp);
      if (!r.valid) {
        errEl.hidden = false;
        errEl.textContent = 'Enter at least one card with a credit limit above $0.';
        return null;
      }
      errEl.hidden = true;

      outBig.textContent = r.utilizationText;
      outSub.textContent = usd(r.totalBalance) + ' in balances ÷ ' + usd(r.totalLimit) + ' in credit limits · ' +
        r.status.label + (r.utilization > r.target ? ' · above your ' + r.target + '% target' : ' · at or below your ' + r.target + '% target');

      outTargetBal.textContent = usd(r.targetBalance);
      outTargetSub.textContent = 'Total balance allowed at ' + r.target + '% utilization';
      outPay.textContent = usd(r.payToTargetOverall);
      outPaySub.textContent = r.payToTargetOverall > 0 ? 'Pay this much to bring overall utilization to ' + r.target + '%' : 'Already at or below target';
      outPayAll.textContent = usd(r.payEveryCard);
      outPayAllSub.textContent = r.payEveryCard > 0 ? 'Pay this much to bring every card under ' + r.target + '%' : 'Every card is under the target';
      outHighest.textContent = r.highest ? round1(r.highest.utilization).toFixed(1) + '%' : '—';
      outHighestSub.textContent = r.highest ? 'Card ' + r.highest.index + ' · ' + usd(r.highest.balance) + ' of ' + usd(r.highest.limit) : 'No cards entered';

      outNote.textContent = r.payToTargetOverall > 0
        ? 'To reach ' + r.target + '% without paying down balances, you would need about ' + usd(r.extraLimitNeeded) +
          ' more total credit limit. Or pay down ' + usd(r.payToTargetOverall) + ' — paying ' + usd(r.payEveryCard) +
          ' also brings every individual card to ' + r.target + '% or less.'
        : 'Your overall utilization is already at or below ' + r.target + '%. Keep balances low and pay on time — payment history is the biggest scoring factor.';

      var html = '';
      r.cards.forEach(function (c) {
        var utilText = c.utilization === null ? '—' : round1(c.utilization).toFixed(1) + '%';
        html += '<tr><th scope="row">Card ' + c.index + '</th>' +
          '<td class="num">' + usd(c.balance) + '</td>' +
          '<td class="num">' + usd(c.limit) + '</td>' +
          '<td class="num">' + utilText + '</td>' +
          '<td>' + escHtml(c.status.label) + '</td>' +
          '<td class="num">' + (c.payToTarget > 0 ? usd(c.payToTarget) : '$0') + '</td></tr>';
      });
      outRows.innerHTML = html;
      return r;
    }

    form.addEventListener('submit', function (e) { e.preventDefault(); if (render()) trackUse(); });
    form.addEventListener('input', function () { render(); });
    form.addEventListener('change', function () { render(); trackUse(); });

    var chips = document.getElementById('cu-target-chips');
    if (chips) {
      chips.addEventListener('click', function (e) {
        var btn = e.target.closest ? e.target.closest('button[data-target]') : null;
        if (!btn) return;
        targetEl.value = btn.getAttribute('data-target');
        if (render()) trackUse();
      });
    }

    var resetEl = document.getElementById('cu-reset');
    if (resetEl) {
      resetEl.addEventListener('click', function () {
        var defBal = ['5000', '3000', '1000'];
        var defLim = ['10000', '6000', '4000'];
        for (var k = 0; k < MAX_CARDS; k++) {
          balances[k].value = defBal[k];
          limits[k].value = defLim[k];
        }
        targetEl.value = '30';
        render();
        trackReset();
      });
    }

    render();
  }

  var api = {
    MAX_CARDS: MAX_CARDS,
    statusFor: statusFor,
    calcUtil: calcUtil,
    toNumber: toNumber
  };
  if (typeof module !== 'undefined' && module.exports) module.exports = api;
  root.CreditUtil = api;

  if (typeof document !== 'undefined') {
    if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', initDom);
    else initDom();
  }
})(typeof window !== 'undefined' ? window : this);
