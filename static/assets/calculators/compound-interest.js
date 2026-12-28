/* World Daily Brief — High-Yield Savings & Compound Interest Calculator
   - 100% client-side: no network calls, no cookies, no localStorage.
   - Core math: CompoundCalc.calc(input) returns rounded results and a year-by-year table.
   - Model: the annual rate (APY field) is compounded n times per year (monthly 12 / daily 365 /
     annually 1); monthly contributions are added at the end of each month and grow at the
     monthly-equivalent factor (1 + r/n)^(n/12). Effective APY = (1 + r/n)^n - 1.
   - Exposed on window.CompoundCalc for unit tests. */
(function (root) {
  'use strict';

  var FREQ = {
    monthly: { key: 'monthly', label: 'Monthly', n: 12 },
    daily: { key: 'daily', label: 'Daily', n: 365 },
    annually: { key: 'annually', label: 'Annually', n: 1 }
  };

  var DEFAULTS = { initial: 10000, monthly: 500, apy: 4.5, years: 10, frequency: 'monthly' };
  var LIMITS = { apyMin: 0, apyMax: 30, yearsMin: 1, yearsMax: 40 };

  var ERROR_TEXT = 'Enter a deposit and monthly contribution of $0 or more, an APY from 0 to 30, and a whole number of years from 1 to 40.';

  /* ---- formatting helpers ---- */

  function round2(x) {
    var scaled = x * 100;
    var r = Math.round(scaled + (scaled >= 0 ? 1e-7 : -1e-7));
    return r === 0 ? 0 : r / 100;
  }

  function formatUSD(value) {
    var v = round2(Number(value) || 0);
    var neg = v < 0;
    v = Math.abs(v);
    var parts = v.toFixed(2).split('.');
    var whole = parts[0];
    var out = '';
    var count = 0;
    for (var i = whole.length - 1; i >= 0; i--) {
      out = whole.charAt(i) + out;
      count += 1;
      if (count % 3 === 0 && i > 0) out = ',' + out;
    }
    return (neg ? '-$' : '$') + out + '.' + parts[1];
  }

  function trimZero(s) { return s.replace(/\.0$/, ''); }

  function compactUSD(value) {
    var v = Number(value) || 0;
    if (v >= 1e9) return '$' + trimZero((v / 1e9).toFixed(1)) + 'B';
    if (v >= 1e6) return '$' + trimZero((v / 1e6).toFixed(1)) + 'M';
    if (v >= 1e4) return '$' + Math.round(v / 1e3) + 'k';
    if (v >= 1e3) return '$' + trimZero((v / 1e3).toFixed(1)) + 'k';
    return '$' + Math.round(v);
  }

  function formatPercent(value, digits) {
    var d = typeof digits === 'number' ? digits : 2;
    var v = Number(value) || 0;
    var f = Math.pow(10, d);
    return (Math.round((v + 1e-9) * f) / f).toFixed(d) + '%';
  }

  function yearWord(y) {
    return y + (y === 1 ? ' year' : ' years');
  }

  function escHtml(s) {
    return String(s == null ? '' : s)
      .replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;')
      .replace(/"/g, '&quot;').replace(/'/g, '&#39;');
  }

  /* ---- input parsing ---- */

  function parseAmount(value) {
    if (typeof value === 'number') return isFinite(value) ? value : NaN;
    var s = String(value == null ? '' : value).trim().toLowerCase();
    if (!s) return NaN;
    s = s.replace(/[$,\s]/g, '').replace(/%$/, '');
    var mult = 1;
    var last = s.charAt(s.length - 1);
    if (last === 'k') { mult = 1000; s = s.slice(0, -1); }
    else if (last === 'm') { mult = 1000000; s = s.slice(0, -1); }
    if (!/^\d*\.?\d+$/.test(s) && !/^\d+\.$/.test(s)) return NaN;
    var v = Number(s);
    return isFinite(v) ? v * mult : NaN;
  }

  function parsePercent(value) {
    if (typeof value === 'number') return isFinite(value) ? value : NaN;
    var s = String(value == null ? '' : value).trim().toLowerCase();
    if (!s) return NaN;
    s = s.replace(/[%,\s]/g, '');
    if (!/^\d*\.?\d+$/.test(s) && !/^\d+\.$/.test(s)) return NaN;
    var v = Number(s);
    return isFinite(v) ? v : NaN;
  }

  /* ---- core calculation ---- */

  function calc(input) {
    input = input || {};
    var initial = Number(input.initial);
    var monthly = Number(input.monthly);
    var apy = Number(input.apy);
    var years = Number(input.years);
    var freqKey = String(input.frequency || 'monthly').toLowerCase();
    if (!FREQ[freqKey]) freqKey = 'monthly';

    if (!isFinite(initial) || !isFinite(monthly) || !isFinite(apy) || !isFinite(years)) return null;
    if (initial < 0 || monthly < 0) return null;
    if (apy < LIMITS.apyMin || apy > LIMITS.apyMax) return null;
    if (years < LIMITS.yearsMin || years > LIMITS.yearsMax || Math.floor(years) !== years) return null;

    var f = FREQ[freqKey];
    var n = f.n;
    var i = (apy / 100) / n;
    var mf = Math.pow(1 + i, n / 12);

    function balance(y) {
      var grown = initial * Math.pow(1 + i, n * y);
      if (monthly === 0) return grown;
      if (i === 0) return grown + monthly * 12 * y;
      return grown + monthly * (Math.pow(mf, 12 * y) - 1) / (mf - 1);
    }

    var months = 12 * years;
    var endingBalance = round2(balance(years));
    var totalContributions = round2(initial + monthly * months);
    var totalInterest = round2(endingBalance - totalContributions);
    var effectiveApy = (Math.pow(1 + i, n) - 1) * 100;

    var yearly = [];
    var prevEnd = round2(initial);
    for (var y = 1; y <= years; y++) {
      var end = round2(balance(y));
      var contribThisYear = round2(monthly * 12);
      var interestY = round2(end - prevEnd - contribThisYear);
      var contributedToDate = round2(initial + monthly * 12 * y);
      yearly.push({
        year: y,
        startBalance: prevEnd,
        contributions: contribThisYear,
        interest: interestY,
        endBalance: end,
        totalContributions: contributedToDate,
        totalInterest: round2(end - contributedToDate)
      });
      prevEnd = end;
    }

    return {
      frequency: freqKey,
      frequencyLabel: f.label,
      periodsPerYear: n,
      periodicRate: i,
      initial: initial,
      monthly: monthly,
      apy: apy,
      years: years,
      months: months,
      effectiveApy: effectiveApy,
      endingBalance: endingBalance,
      totalContributions: totalContributions,
      totalInterest: totalInterest,
      interestToContributions: totalContributions > 0 ? (totalInterest / totalContributions) * 100 : 0,
      interestShare: endingBalance > 0 ? (totalInterest / endingBalance) * 100 : 0,
      yearly: yearly
    };
  }

  function describePlan(r) {
    var bits = [];
    if (r.initial > 0) bits.push(formatUSD(r.initial) + ' initial deposit');
    if (r.monthly > 0) bits.push(formatUSD(r.monthly) + '/month');
    var dep = bits.length ? bits.join(' + ') : 'No deposits';
    return dep + ' at ' + r.apy.toFixed(2) + '% APY, compounded ' +
      r.frequencyLabel.toLowerCase() + ', for ' + yearWord(r.years);
  }

  function buildNote(r) {
    if (r.totalContributions <= 0) {
      return 'Enter a deposit or a monthly contribution to see your savings grow.';
    }
    if (r.totalInterest <= 0) {
      return 'With a ' + r.apy.toFixed(2) + '% APY, the ending balance equals your total contributions of ' +
        formatUSD(r.totalContributions) + '.';
    }
    return 'After ' + yearWord(r.years) + ', ' + formatUSD(r.totalContributions) +
      ' in contributions grows to ' + formatUSD(r.endingBalance) + ' — ' +
      formatUSD(r.totalInterest) + ' of that is interest earned.';
  }

  /* ---- SVG chart (pure SVG, no libraries) ---- */

  function buildChartSvg(r, width) {
    var W = Math.max(280, Math.floor(width || 640));
    var H = W < 460 ? 230 : 250;
    var padL = 50;
    var padR = 10;
    var padT = 14;
    var padB = 30;
    var plotW = W - padL - padR;
    var plotH = H - padT - padB;
    var rows = (r && r.yearly) || [];
    if (!rows.length) return '';
    var Y = rows.length;
    var maxV = rows[Y - 1].endBalance || 1;
    var band = plotW / Y;
    var barW = Math.max(3, Math.min(26, band * 0.66));
    var parts = [];
    parts.push('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 ' + W + ' ' + H +
      '" width="100%" height="' + H + '" aria-hidden="true" focusable="false">');

    /* horizontal grid lines + y-axis labels */
    var grid = [0, 0.5, 1];
    for (var g = 0; g < grid.length; g++) {
      var frac = grid[g];
      var gy = padT + plotH - frac * plotH;
      parts.push('<line x1="' + padL + '" y1="' + gy.toFixed(1) + '" x2="' + (W - padR) +
        '" y2="' + gy.toFixed(1) + '" stroke="#ddd6c5" stroke-width="1"></line>');
      parts.push('<text x="' + (padL - 6) + '" y="' + (gy + 4).toFixed(1) +
        '" text-anchor="end" font-size="11" fill="#5b6b7d">' + escHtml(compactUSD(frac * maxV)) + '</text>');
    }

    /* stacked bars: contributions (dark blue) + interest (gold) */
    for (var idx = 0; idx < Y; idx++) {
      var row = rows[idx];
      var x = padL + idx * band + (band - barW) / 2;
      var base = padT + plotH;
      var totalH = Math.max(0, (row.endBalance / maxV) * plotH);
      var contribH = Math.max(0, (row.totalContributions / maxV) * plotH);
      if (contribH > totalH) contribH = totalH;
      var interestH = Math.max(0, totalH - contribH);
      var tip = 'Year ' + row.year + ': ' + formatUSD(row.endBalance) + ' balance — ' +
        formatUSD(row.totalContributions) + ' contributed + ' + formatUSD(row.totalInterest) + ' interest';
      parts.push('<g><title>' + escHtml(tip) + '</title>');
      if (contribH > 0) {
        parts.push('<rect x="' + x.toFixed(1) + '" y="' + (base - contribH).toFixed(1) +
          '" width="' + barW.toFixed(1) + '" height="' + contribH.toFixed(1) +
          '" fill="#163e66" rx="1"></rect>');
      }
      if (interestH > 0.05) {
        parts.push('<rect x="' + x.toFixed(1) + '" y="' + (base - totalH).toFixed(1) +
          '" width="' + barW.toFixed(1) + '" height="' + interestH.toFixed(1) +
          '" fill="#c9962e" rx="1"></rect>');
      }
      parts.push('</g>');
    }

    /* x-axis year labels — thin them out when the bars get narrow */
    var maxLabels = Math.max(2, Math.floor(plotW / 34));
    var step = Math.max(1, Math.ceil(Y / maxLabels));
    var labelIdx = [];
    for (var li = 0; li < Y; li++) {
      if ((li + 1) % step === 0 || li === Y - 1) labelIdx.push(li);
    }
    if (labelIdx.length >= 2) {
      var lastLi = labelIdx[labelIdx.length - 1];
      var prevLi = labelIdx[labelIdx.length - 2];
      if (lastLi - prevLi < Math.max(1, Math.floor(step / 2))) labelIdx.splice(labelIdx.length - 2, 1);
    }
    for (var k = 0; k < labelIdx.length; k++) {
      var j = labelIdx[k];
      var cx = padL + j * band + band / 2;
      parts.push('<text x="' + cx.toFixed(1) + '" y="' + (H - 10) +
        '" text-anchor="middle" font-size="11" fill="#5b6b7d">' + rows[j].year + '</text>');
    }
    parts.push('</svg>');
    return parts.join('');
  }

  /* ---- table HTML ---- */

  function buildYearlyRowsHtml(r) {
    var out = '';
    for (var i = 0; i < r.yearly.length; i++) {
      var row = r.yearly[i];
      out += '<tr><th scope="row">Year ' + row.year + '</th>' +
        '<td class="num">' + formatUSD(row.startBalance) + '</td>' +
        '<td class="num">' + formatUSD(row.contributions) + '</td>' +
        '<td class="num">' + formatUSD(row.interest) + '</td>' +
        '<td class="num"><strong>' + formatUSD(row.endBalance) + '</strong></td></tr>';
    }
    return out;
  }

  function buildYearlyFootHtml(r) {
    return '<tr><th scope="row">Total after ' + yearWord(r.years) + '</th>' +
      '<td class="num">—</td>' +
      '<td class="num">' + formatUSD(r.totalContributions) + '</td>' +
      '<td class="num">' + formatUSD(r.totalInterest) + '</td>' +
      '<td class="num">' + formatUSD(r.endingBalance) + '</td></tr>';
  }

  /* ---- page wiring ---- */

  function initCompoundPage() {
    var form = document.getElementById('ci-form');
    if (!form) return;

    var initialEl = document.getElementById('ci-initial');
    var monthlyEl = document.getElementById('ci-monthly');
    var apyEl = document.getElementById('ci-apy');
    var yearsEl = document.getElementById('ci-years');
    var rangeEl = document.getElementById('ci-years-range');
    var freqEls = form.querySelectorAll('input[name="ci-freq"]');
    var resetBtn = document.getElementById('ci-reset');
    var presetsEl = document.getElementById('ci-presets');
    var errorEl = document.getElementById('ci-error');

    var kickerEl = document.getElementById('ci-kicker');
    var endingEl = document.getElementById('ci-ending');
    var subEl = document.getElementById('ci-sub');
    var factContribEl = document.getElementById('ci-fact-contrib');
    var factContribNoteEl = document.getElementById('ci-fact-contrib-note');
    var factInterestEl = document.getElementById('ci-fact-interest');
    var factInterestNoteEl = document.getElementById('ci-fact-interest-note');
    var factApyEl = document.getElementById('ci-fact-apy');
    var factApyNoteEl = document.getElementById('ci-fact-apy-note');
    var factShareEl = document.getElementById('ci-fact-share');
    var noteEl = document.getElementById('ci-note');
    var chartEl = document.getElementById('ci-chart');
    var tbodyEl = document.getElementById('ci-yearly');
    var tfootEl = document.getElementById('ci-yearly-foot');

    var lastResult = null;
    var resizeTimer = null;

    /* GA4 — calculator use event (once per page view) and reset event. Must never break the calculator. */
    var useTracked = false;
    var lastResetAt = 0;
    function trackCalc(eventName) {
      try {
        if (typeof gtag === 'function') {
          gtag('event', eventName, { calculator_name: 'compound-interest', site_sub: 'world' });
        }
      } catch (e) { /* analytics must never break the calculator */ }
    }
    function trackUse() {
      if (useTracked) return;
      useTracked = true;
      trackCalc('calculator_use');
    }
    function trackReset() {
      var now = Date.now();
      if (now - lastResetAt < 1000) return;
      lastResetAt = now;
      trackCalc('calculator_reset');
    }

    function checkedFreq() {
      for (var i = 0; i < freqEls.length; i++) {
        if (freqEls[i].checked) return freqEls[i].value;
      }
      return 'monthly';
    }

    function showError(msg) {
      if (!errorEl) return;
      errorEl.textContent = msg;
      errorEl.hidden = false;
    }

    function clearError() {
      if (!errorEl) return;
      errorEl.textContent = '';
      errorEl.hidden = true;
    }

    function readInputs() {
      return {
        initial: parseAmount(initialEl ? initialEl.value : ''),
        monthly: parseAmount(monthlyEl ? monthlyEl.value : ''),
        apy: parsePercent(apyEl ? apyEl.value : ''),
        years: parseAmount(yearsEl ? yearsEl.value : ''),
        frequency: checkedFreq()
      };
    }

    function renderChart(r) {
      if (!chartEl) return;
      var w = chartEl.clientWidth || 640;
      chartEl.innerHTML = buildChartSvg(r, w);
      chartEl.setAttribute('aria-label',
        'Stacked bar chart of estimated balance by year: contributions in dark blue, interest in gold. ' +
        'After ' + yearWord(r.years) + ' the balance is ' + formatUSD(r.endingBalance) +
        ', of which ' + formatUSD(r.totalInterest) + ' is interest. See the year-by-year table below.');
    }

    function render(r) {
      lastResult = r;
      if (endingEl) endingEl.textContent = formatUSD(r.endingBalance);
      if (kickerEl) kickerEl.textContent = 'Estimated balance after ' + yearWord(r.years);
      if (subEl) subEl.textContent = describePlan(r);

      if (factContribEl) factContribEl.textContent = formatUSD(r.totalContributions);
      if (factContribNoteEl) {
        if (r.monthly > 0 && r.initial > 0) factContribNoteEl.textContent = 'Initial deposit + ' + r.months + ' monthly deposits';
        else if (r.monthly > 0) factContribNoteEl.textContent = r.months + ' monthly deposits';
        else factContribNoteEl.textContent = 'Initial deposit only';
      }
      if (factInterestEl) factInterestEl.textContent = formatUSD(r.totalInterest);
      if (factInterestNoteEl) {
        factInterestNoteEl.textContent = r.totalContributions > 0
          ? formatPercent(r.interestToContributions, 1) + ' of your contributions'
          : 'No contributions yet';
      }
      if (factApyEl) factApyEl.textContent = formatPercent(r.effectiveApy, 2);
      if (factApyNoteEl) {
        factApyNoteEl.textContent = r.frequency === 'annually'
          ? 'Equals the rate you entered (compounded annually)'
          : 'From ' + r.apy.toFixed(2) + '% compounded ' + r.frequencyLabel.toLowerCase();
      }
      if (factShareEl) factShareEl.textContent = formatPercent(r.interestShare, 1);
      if (noteEl) noteEl.textContent = buildNote(r);

      if (tbodyEl) tbodyEl.innerHTML = buildYearlyRowsHtml(r);
      if (tfootEl) tfootEl.innerHTML = buildYearlyFootHtml(r);
      renderChart(r);
    }

    function update() {
      var r = calc(readInputs());
      if (!r) {
        showError(ERROR_TEXT);
        return false;
      }
      clearError();
      render(r);
      return true;
    }

    function applyPreset(btn) {
      if (initialEl) initialEl.value = formatInputNumber(parseAmount(btn.getAttribute('data-initial')));
      if (monthlyEl) monthlyEl.value = formatInputNumber(parseAmount(btn.getAttribute('data-monthly')));
      if (apyEl) apyEl.value = Number(btn.getAttribute('data-apy')).toFixed(2);
      if (yearsEl) yearsEl.value = String(btn.getAttribute('data-years'));
      if (rangeEl) rangeEl.value = String(btn.getAttribute('data-years'));
      var want = btn.getAttribute('data-freq') || 'monthly';
      for (var i = 0; i < freqEls.length; i++) freqEls[i].checked = (freqEls[i].value === want);
      return update();
    }

    function formatInputNumber(n) {
      if (!isFinite(n)) return '';
      var s = (Math.round(n * 100) / 100).toFixed(2);
      s = s.replace(/\.00$/, '').replace(/(\.\d)0$/, '$1');
      var p = s.split('.');
      p[0] = p[0].replace(/\B(?=(\d{3})+(?!\d))/g, ',');
      return p.join('.');
    }

    form.addEventListener('submit', function (ev) {
      ev.preventDefault();
      if (update()) trackUse();
    });

    form.addEventListener('input', function (ev) {
      if (ev.target === yearsEl && rangeEl) {
        var yv = parseAmount(yearsEl.value);
        if (isFinite(yv) && yv >= LIMITS.yearsMin && yv <= LIMITS.yearsMax) rangeEl.value = String(Math.floor(yv));
      } else if (ev.target === rangeEl && yearsEl) {
        yearsEl.value = rangeEl.value;
      }
      if (update()) trackUse();
    });

    form.addEventListener('change', function (ev) {
      if (ev.target === rangeEl && yearsEl) yearsEl.value = rangeEl.value;
      if (update()) trackUse();
    });

    if (resetBtn) {
      resetBtn.addEventListener('click', function () {
        if (initialEl) initialEl.value = formatInputNumber(DEFAULTS.initial);
        if (monthlyEl) monthlyEl.value = formatInputNumber(DEFAULTS.monthly);
        if (apyEl) apyEl.value = DEFAULTS.apy.toFixed(2);
        if (yearsEl) yearsEl.value = String(DEFAULTS.years);
        if (rangeEl) rangeEl.value = String(DEFAULTS.years);
        for (var i = 0; i < freqEls.length; i++) freqEls[i].checked = (freqEls[i].value === DEFAULTS.frequency);
        update();
        trackReset();
      });
    }

    if (presetsEl) {
      presetsEl.addEventListener('click', function (ev) {
        var btn = ev.target && ev.target.closest ? ev.target.closest('button[data-preset]') : null;
        if (!btn) return;
        if (applyPreset(btn)) trackUse();
      });
    }

    if (typeof window !== 'undefined' && window.addEventListener) {
      window.addEventListener('resize', function () {
        if (!lastResult || !chartEl) return;
        clearTimeout(resizeTimer);
        resizeTimer = setTimeout(function () { renderChart(lastResult); }, 120);
      });
    }

    update();
  }

  root.CompoundCalc = {
    calc: calc,
    parseAmount: parseAmount,
    parsePercent: parsePercent,
    formatUSD: formatUSD,
    compactUSD: compactUSD,
    formatPercent: formatPercent,
    describePlan: describePlan,
    buildNote: buildNote,
    buildChartSvg: buildChartSvg,
    buildYearlyRowsHtml: buildYearlyRowsHtml,
    buildYearlyFootHtml: buildYearlyFootHtml,
    DEFAULTS: DEFAULTS,
    LIMITS: LIMITS,
    FREQ: FREQ,
    ERROR_TEXT: ERROR_TEXT
  };

  if (typeof document !== 'undefined') {
    if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', initCompoundPage);
    else initCompoundPage();
  }
})(typeof window !== 'undefined' ? window : globalThis);
