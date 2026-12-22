/* 보편문턱 RENTAL THRESHOLD — 2027 보편형 공공임대 · 통합공공임대 · LH 3개월 이상 공실 3문 판정기
   기준: 2026-12-22 국무회의 「2027년 경제정책방향」·「3대 민생 프로젝트(주거 안심)」,
        보건복지부고시 제2026-157호(2027 기준중위소득, 2027-01-01 시행),
        LH 청약플러스 통합공공임대 입주자격 안내(2026 기준).
   서버 전송 0 · 로그인 0 · 외부 요청은 웹폰트뿐. 체크리스트만 이 브라우저(localStorage)에 저장. */
(function () {
  'use strict';

  /* ── 규정 수치 (2026-12-22 재확인) ───────────────────────────── */
  var D = {
    CHECK_DATE: '2026-12-22',
    /* 2027 기준 중위소득 — 보건복지부고시 제2026-157호(2026-07-29, 2027-01-01 시행) */
    MEDIAN_2027: [0, 2736042, 4480645, 5718091, 6929885, 8063019, 9129201, 10152665],
    STEP_2027: 1023464,          /* 8인 이상 = 7인 + 1,023,464 × (n − 7) */
    /* 2026 기준 중위소득 — 참고용(통합공공임대 2026년 공고 금액 등) */
    MEDIAN_2026: [0, 2564238, 4199292, 5359036, 6494738, 7556719, 8555952, 9515150],
    STEP_2026: 959198,
    /* 보편형 공공임대 (2027 신규) */
    UNIV_INCOME_PCT: 200,        /* 2027 기준 중위소득 200% 이하 */
    UNIV_ASSET: 510000000,       /* 5억 1,000만원 — 2026년 기준(4분위 평균 자산), 2027 공고 갱신 예정 */
    UNIV_NEWLYWED_1X: 10260000,  /* 맞벌이 신혼부부 별도 기준 — 2026 기준 1,026만원 (1인 기준 2배 수준) */
    /* 통합공공임대 (현행) */
    INT_INCOME_PCT: 150,
    INT_PCT_1: 170, INT_PCT_2: 160,
    INT_NEWLY_PCT: 180, INT_NEWLY_PCT_2: 190,
    INT_ASSET: 345000000,        /* 3억 4,500만원 — 2026년 기준 */
    INT_CAR: 45420000,           /* 4,542만원 — 2026년 기준 */
    /* 보편형 임대료율·거주기간 */
    RENT_BRACKETS: [80, 85, 90],
    CHILD_CUT: 5,                /* 미성년 자녀 양육 가구 −5%p */
    TENURE_BASE: 8, TENURE_CHILD: 4, TENURE_MAX: 20,
    YOUTH_SHARE: 50, YOUTH_MAX: 70
  };

  var DEFAULT = {
    size: 4, income: 1100, assets: 40000,   /* 만원 단위: 월 소득 1,100만원 · 총자산 4억원 */
    minors: 0, youth: 'no', newly: 'no', homeless: 'yes', car: 'no',
    market: 100                              /* 시세 월 임대료 100만원(가정) */
  };
  var state = clone(DEFAULT);
  var CHECK_KEY = 'rental.checks.v1';
  var CHECK_TOTAL = 8;

  function $(id) { return document.getElementById(id); }
  function qsa(sel) { return Array.prototype.slice.call(document.querySelectorAll(sel)); }
  function clone(o) { return JSON.parse(JSON.stringify(o)); }
  function round1(n) { return Math.round(n * 10) / 10; }
  function pct1(n) { return round1(n).toFixed(1); }
  function num(n) { return Math.round(n).toLocaleString('ko-KR'); }
  function manWon(m) {
    m = Math.round(m);
    if (m === 0) return '0원';
    var sign = m < 0 ? '−' : '';
    m = Math.abs(m);
    var eok = Math.floor(m / 10000), man = m % 10000;
    if (eok > 0 && man > 0) return sign + eok.toLocaleString('ko-KR') + '억 ' + man.toLocaleString('ko-KR') + '만원';
    if (eok > 0) return sign + eok.toLocaleString('ko-KR') + '억원';
    return sign + man.toLocaleString('ko-KR') + '만원';
  }
  function won(w) {            /* 원 단위 금액 → 만원 단위로 반올림해 표시 */
    return manWon(Math.round((Number(w) || 0) / 10000));
  }
  function wonFull(w) {        /* 원 단위 금액 → 정확한 원 표시 */
    return Math.round(Number(w) || 0).toLocaleString('ko-KR') + '원';
  }
  function numOr(v, dflt) {
    var n = Number(String(v === undefined || v === null ? '' : v).replace(/[^0-9.\-]/g, ''));
    if (!isFinite(n)) return dflt;
    return n;
  }
  function fmtMonthly(m) {
    var r = round1(m);
    return (Math.abs(r - Math.round(r)) < 0.0001 ? num(r) : r.toFixed(1)) + '만원';
  }

  /* ── 계산 엔진 ───────────────────────────────────────────────── */
  function median2027(size) {
    var s = Math.max(1, Math.round(size || 1));
    if (s <= 7) return D.MEDIAN_2027[s];
    return D.MEDIAN_2027[7] + D.STEP_2027 * (s - 7);
  }
  function median2026(size) {
    var s = Math.max(1, Math.round(size || 1));
    if (s <= 7) return D.MEDIAN_2026[s];
    return D.MEDIAN_2026[7] + D.STEP_2026 * (s - 7);
  }

  function rentRate(income, m27, minors) {
    var bracket = income <= m27 ? 0 : (income <= Math.round(m27 * 1.5) ? 1 : 2);
    var base = D.RENT_BRACKETS[bracket];
    var cut = (minors >= 1) ? D.CHILD_CUT : 0;
    return { bracket: bracket, base: base, cut: cut, rate: base - cut };
  }
  function tenureFor(minors) {
    return Math.min(D.TENURE_MAX, D.TENURE_BASE + D.TENURE_CHILD * Math.min(3, Math.max(0, minors)));
  }

  function judge(input) {
    var st = {};
    var k;
    for (k in DEFAULT) st[k] = DEFAULT[k];
    if (input) for (k in input) if (Object.prototype.hasOwnProperty.call(input, k)) st[k] = input[k];

    var size = Math.min(12, Math.max(1, Math.round(Number(st.size) || 1)));
    var incomeMan = Math.max(0, Number(st.income) || 0);
    var assetMan = Math.max(0, Number(st.assets) || 0);
    var marketMan = Math.max(0, Number(st.market) || 0);
    var minors = Math.min(3, Math.max(0, Math.round(Number(st.minors) || 0)));
    var income = Math.round(incomeMan * 10000);
    var assets = Math.round(assetMan * 10000);
    var m27 = median2027(size);
    var m26 = median2026(size);
    var incomePct = m27 > 0 ? income / m27 * 100 : 0;
    var newly = st.newly === 'yes';
    var homeless = st.homeless !== 'no';
    var car = st.car === 'yes';
    var youth = st.youth === 'yes';

    /* ① 보편형 공공임대 (2027) */
    var uBaseLimit = m27 * D.UNIV_INCOME_PCT / 100;
    var uNewlyLimit = (newly && size >= 2) ? D.MEDIAN_2027[1] * (D.UNIV_INCOME_PCT / 100) * 2 : 0;
    var uLimit = Math.round(Math.max(uBaseLimit, uNewlyLimit));
    var uIncomeOk = income <= uLimit;
    var uAssetOk = assets <= D.UNIV_ASSET;
    var u = {
      ok: homeless && uIncomeOk && uAssetOk,
      homelessOk: homeless, incomeOk: uIncomeOk, assetOk: uAssetOk,
      incomeLimit: uLimit, incomeBase: Math.round(uBaseLimit), newlyApplied: uNewlyLimit > uBaseLimit,
      incomeMargin: uLimit - income, assetLimit: D.UNIV_ASSET, assetMargin: D.UNIV_ASSET - assets
    };

    /* ② 통합공공임대 (현행) — 일반공급 150%(1인 170%·2인 160%), 신혼부부·한부모 맞벌이 180%(2인 190%) */
    var iPct = size === 1 ? D.INT_PCT_1 : (size === 2 ? D.INT_PCT_2 : D.INT_INCOME_PCT);
    if (newly && size >= 2) iPct = size === 2 ? D.INT_NEWLY_PCT_2 : D.INT_NEWLY_PCT;
    var iLimit = Math.round(m27 * iPct / 100);
    var iIncomeOk = income <= iLimit;
    var iAssetOk = assets <= D.INT_ASSET;
    var iCarOk = !car;
    var ig = {
      ok: homeless && iIncomeOk && iAssetOk && iCarOk,
      homelessOk: homeless, incomeOk: iIncomeOk, assetOk: iAssetOk, carOk: iCarOk,
      pct: iPct, incomeLimit: iLimit, incomeMargin: iLimit - income,
      assetLimit: D.INT_ASSET, assetMargin: D.INT_ASSET - assets, carLimit: D.INT_CAR
    };

    /* ③ LH 3개월 이상 공실 — 무주택자면 소득·자산 기준 한시 면제 */
    var lh = { ok: homeless, homelessOk: homeless };

    /* 보편형 임대료율·거주기간 */
    var rr = rentRate(income, m27, minors);
    var rent = {
      bracket: rr.bracket, base: rr.base, cut: rr.cut, rate: rr.rate,
      market: marketMan, monthly: round1(marketMan * rr.rate / 100),
      tenure: tenureFor(minors), minors: minors, youth: youth,
      youthShare: youth ? D.YOUTH_SHARE : 0
    };

    return {
      st: st, size: size, income: income, assets: assets, incomeMan: incomeMan, assetMan: assetMan,
      m27: m27, m26: m26, incomePct: incomePct,
      newly: newly, homeless: homeless, car: car, youth: youth, minors: minors,
      u: u, i: ig, lh: lh, rent: rent
    };
  }

  /* ── 결과 문구 ───────────────────────────────────────────────── */
  function verdictOf(j) {
    var out = { tone: 'emerald', main: '', sub: '', chips: [] };
    if (!j.homeless) {
      out.tone = 'coral';
      out.main = '무주택 요건 <em>미충족</em>';
      out.sub = '세 문 모두 <b>무주택</b>이 기본 요건이에요. 보편형·통합공공임대는 <b>무주택세대구성원</b>, LH 공실은 <b>무주택자</b> 대상이에요. 접어 둔 세부 옵션에서 무주택 여부를 바꿀 수 있어요.';
    } else if (j.u.ok) {
      out.tone = 'emerald';
      out.main = '보편형 공공임대 <em>문이 열려요</em>';
      out.sub = '소득이 2027 중위 200% 선(' + won(j.u.incomeLimit) + ')보다 <b>' + won(j.u.incomeMargin) + ' 아래</b>, 총자산이 5억 1,000만원 선보다 <b>' + won(j.u.assetMargin) + ' 아래</b>예요. 2027년 모집에 신청할 수 있고, 입주는 <b>추첨</b>이에요.';
    } else {
      out.tone = j.i.ok ? 'amber' : 'coral';
      var over = [];
      if (!j.u.incomeOk) over.push('소득 ' + won(-j.u.incomeMargin) + ' 초과');
      if (!j.u.assetOk) over.push('자산 ' + won(-j.u.assetMargin) + ' 초과');
      out.main = '보편형 <em>문턱 초과</em>';
      out.sub = '2027 보편형 기준으로 <b>' + over.join(' · ') + '</b>예요. ' +
        (j.i.ok ? '현행 통합공공임대 문은 <b>통과</b>해요.' :
          (j.lh.ok ? '소득·자산과 무관한 <b>LH 3개월 이상 공실</b> 모집은 신청할 수 있어요.' : ''));
    }
    out.chips = [
      '보편형 ' + (j.u.ok ? '✓' : '✗'),
      '통합공공임대 ' + (j.i.ok ? '✓' : '✗'),
      'LH 공실 ' + (j.lh.ok ? '✓' : '✗'),
      j.homeless ? '무주택' : '유주택',
      j.size + '인 · 월 ' + num(j.incomeMan) + '만원 · 자산 ' + manWon(j.assetMan)
    ];
    return out;
  }

  function onOff(b, on) {
    b.classList.toggle('is-on', on);
    if (b.getAttribute('role') === 'radio') b.setAttribute('aria-checked', on ? 'true' : 'false');
    else b.setAttribute('aria-pressed', on ? 'true' : 'false');
  }

  function gateRow(kind, title, value, detail) {
    var ic = kind === 'ok' ? '✓' : (kind === 'no' ? '✕' : (kind === 'warn' ? '!' : '·'));
    return '<li class="gate-row ' + kind + '"><span class="gate-ic" aria-hidden="true">' + ic + '</span>' +
      '<span class="gate-t">' + title + (detail ? '<i>' + detail + '</i>' : '') + '</span>' +
      '<span class="gate-v">' + value + '</span></li>';
  }

  /* ── 렌더 ────────────────────────────────────────────────────── */
  function render() {
    var st = state;
    var j = judge(st);

    /* 컨트롤 상태 */
    qsa('.opt[data-size]').forEach(function (b) { onOff(b, Number(b.getAttribute('data-size')) === j.size); });
    qsa('.opt[data-minors]').forEach(function (b) { onOff(b, Number(b.getAttribute('data-minors')) === j.minors); });
    qsa('.opt[data-youth]').forEach(function (b) { onOff(b, b.getAttribute('data-youth') === st.youth); });
    qsa('.opt[data-newly]').forEach(function (b) { onOff(b, b.getAttribute('data-newly') === st.newly); });
    qsa('.opt[data-homeless]').forEach(function (b) { onOff(b, b.getAttribute('data-homeless') === st.homeless); });
    qsa('.opt[data-car]').forEach(function (b) { onOff(b, b.getAttribute('data-car') === st.car); });
    ['income', 'assets', 'market'].forEach(function (id) {
      var el = $(id);
      if (el && document.activeElement !== el) el.value = st[id];
    });
    qsa('.qchip[data-income]').forEach(function (b) { b.setAttribute('aria-pressed', Number(b.getAttribute('data-income')) === Number(st.income) ? 'true' : 'false'); });
    qsa('.qchip[data-assets]').forEach(function (b) { b.setAttribute('aria-pressed', Number(b.getAttribute('data-assets')) === Number(st.assets) ? 'true' : 'false'); });
    qsa('.qchip[data-market]').forEach(function (b) { b.setAttribute('aria-pressed', Number(b.getAttribute('data-market')) === Number(st.market) ? 'true' : 'false'); });

    /* 오늘 날짜 */
    if ($('today')) $('today').textContent = todayISO();

    /* ── verdict ── */
    var v = verdictOf(j);
    if ($('verdict')) $('verdict').setAttribute('data-tone', v.tone);
    if ($('v-main')) $('v-main').innerHTML = v.main;
    if ($('v-sub')) $('v-sub').innerHTML = v.sub;
    if ($('v-chips')) $('v-chips').innerHTML = v.chips.map(function (c) { return '<span class="vchip">' + c + '</span>'; }).join('');

    /* ── KPI ── */
    if ($('k-ratio')) {
      $('k-ratio').textContent = pct1(j.incomePct) + '%';
      $('k-ratio-s').textContent = '월 ' + num(j.incomeMan) + '만원 ÷ 중위 ' + won(j.m27);
    }
    if ($('k-limit200')) {
      $('k-limit200').textContent = won(j.u.incomeLimit);
      $('k-limit200-s').textContent = '2027 중위 200%' + (j.u.newlyApplied ? ' · 맞벌이 신혼 별도' : '');
    }
    if ($('k-limit150')) {
      $('k-limit150').textContent = won(j.i.incomeLimit);
      $('k-limit150-s').textContent = '통합공공임대 일반공급 · 중위 ' + j.i.pct + '%';
    }
    if ($('k-asset')) {
      $('k-asset').textContent = j.u.assetMargin >= 0 ? '여유 ' + won(j.u.assetMargin) : won(-j.u.assetMargin) + ' 초과';
      $('k-asset-s').textContent = '한도 5억 1,000만원 (2026 기준)';
      var ab = $('k-asset-box') || $('k-asset').parentNode;
      if (ab && ab.classList) { ab.classList.toggle('hi', j.u.assetMargin >= 0); ab.classList.toggle('warn', j.u.assetMargin < 0); }
    }

    /* ── ① 보편형 ── */
    var du = $('door-universal');
    if (du) {
      du.classList.toggle('is-ok', j.u.ok);
      du.classList.toggle('is-no', !j.u.ok);
      $('du-status').innerHTML = !j.homeless ? '무주택 아님<small>무주택 가구만 신청할 수 있어요</small>' :
        (j.u.ok ? '가능<small>2027 중위 200% · 자산 5억 1,000만원 이하 충족</small>' :
          '문턱 초과<small>' + (!j.u.incomeOk ? '소득 ' + won(-j.u.incomeMargin) + ' 초과' : '') + (!j.u.incomeOk && !j.u.assetOk ? ' · ' : '') + (!j.u.assetOk ? '자산 ' + won(-j.u.assetMargin) + ' 초과' : '') + '</small>');
      $('du-rows').innerHTML =
        gateRow(j.homeless ? 'ok' : 'no', '무주택', j.homeless ? '충족' : '필요', '무주택세대구성원(청년은 본인)') +
        gateRow(j.u.incomeOk ? 'ok' : 'no', '월 소득 ' + num(j.incomeMan) + '만원',
          j.u.incomeOk ? '여유 ' + won(j.u.incomeMargin) : won(-j.u.incomeMargin) + ' 초과',
          '한도 ' + wonFull(j.u.incomeLimit) + ' · 중위 200%' + (j.u.newlyApplied ? ' · 맞벌이 신혼 별도' : '')) +
        gateRow(j.u.assetOk ? 'ok' : 'no', '총자산 ' + manWon(j.assetMan),
          j.u.assetOk ? '여유 ' + won(j.u.assetMargin) : won(-j.u.assetMargin) + ' 초과',
          '한도 5억 1,000만원 (2026 기준 · 2027 갱신 예정)');
    }

    /* ── ② 통합공공임대 ── */
    var di = $('door-integrated');
    if (di) {
      di.classList.toggle('is-ok', j.i.ok);
      di.classList.toggle('is-no', !j.i.ok);
      $('di-status').innerHTML = !j.homeless ? '무주택 아님<small>무주택세대구성원만 신청할 수 있어요</small>' :
        (j.i.ok ? '가능<small>중위 ' + j.i.pct + '% · 총자산 3억 4,500만원 이하 충족</small>' :
          '초과<small>' + (!j.i.incomeOk ? '소득 ' + won(-j.i.incomeMargin) + ' 초과' : '') + (!j.i.incomeOk && (!j.i.assetOk || !j.i.carOk) ? ' · ' : '') + (!j.i.assetOk ? '자산 ' + won(-j.i.assetMargin) + ' 초과' : '') + (!j.i.assetOk && !j.i.carOk ? ' · ' : '') + (!j.i.carOk ? '자동차 기준 초과' : '') + '</small>');
      $('di-rows').innerHTML =
        gateRow(j.homeless ? 'ok' : 'no', '무주택세대구성원', j.homeless ? '충족' : '필요', '세대원 전원 무주택') +
        gateRow(j.i.incomeOk ? 'ok' : 'no', '월 소득 ' + num(j.incomeMan) + '만원',
          j.i.incomeOk ? '여유 ' + won(j.i.incomeMargin) : won(-j.i.incomeMargin) + ' 초과',
          '한도 ' + wonFull(j.i.incomeLimit) + ' · 중위 ' + j.i.pct + '%' + (j.size <= 2 && !j.newly ? ' · ' + j.size + '인' : '') + (j.newly && j.size >= 2 ? ' · 맞벌이 신혼' : '')) +
        gateRow(j.i.assetOk ? 'ok' : 'no', '총자산 ' + manWon(j.assetMan),
          j.i.assetOk ? '여유 ' + won(j.i.assetMargin) : won(-j.i.assetMargin) + ' 초과',
          '한도 3억 4,500만원 (2026 기준)') +
        gateRow(j.i.carOk ? 'ok' : 'no', '자동차 가액', j.i.carOk ? '기준 이하' : '기준 초과',
          '4,542만원 이하 (2026 기준 · 1대당)');
    }

    /* ── ③ LH 공실 ── */
    var dl = $('door-lh');
    if (dl) {
      dl.classList.toggle('is-ok', j.lh.ok);
      dl.classList.toggle('is-no', !j.lh.ok);
      $('dl-status').innerHTML = j.lh.ok ? '신청 가능<small>무주택자면 소득·자산 기준 한시 면제</small>' : '무주택 아님<small>무주택자만 신청할 수 있어요</small>';
      $('dl-rows').innerHTML =
        gateRow(j.homeless ? 'ok' : 'no', '무주택', j.homeless ? '충족' : '필요', '무주택자 대상') +
        gateRow('ok', '소득·자산 기준', '한시 면제', '3개월 이상 공실 주택 — 입주자 모집 시 미적용') +
        gateRow('ok', '유형별 입주 제한', '완화', '청년형 등 특정 유형도 일반 수요자 입주');
    }

    /* ── 임대료율·거주기간 ── */
    if ($('rent-boxes')) {
      var r = j.rent;
      var bLabel = ['중위 100% 이하', '중위 100~150%', '중위 150% 초과'][r.bracket];
      $('rent-boxes').innerHTML =
        '<div class="calc-box gr"><span>내 임대료율</span><b>' + r.rate + '%</b><i>시세 대비 · ' + bLabel + (r.cut ? ' · 자녀 −5%p' : '') + '</i></div>' +
        '<div class="calc-box"><span>예상 월 임대료</span><b>' + fmtMonthly(r.monthly) + '</b><i>시세 ' + num(r.market) + '만원 × ' + r.rate + '%</i></div>' +
        '<div class="calc-box"><span>거주기간</span><b>' + r.tenure + '년</b><i>' + (r.minors === 0 ? '기본 8년' : '기본 8년 + 자녀 ' + (r.minors === 3 ? '3명 이상' : r.minors + '명') + ' × 4년') + '</i></div>' +
        '<div class="calc-box' + (r.youth ? ' am' : '') + '"><span>청년 우선 (19~39세)</span><b>' + (r.youth ? '우선 공급' : '해당 없음') + '</b><i>' + (r.youth ? '전체 물량 50% 이상 (최대 70%)' : '일반 추첨 · 세부 옵션에서 선택') + '</i></div>';
      var br = '';
      [0, 1, 2].forEach(function (i) {
        var rate = D.RENT_BRACKETS[i] - r.cut;
        var lab = ['중위 100% 이하', '중위 100~150%', '중위 150% 초과'][i];
        br += '<div class="rb' + (i === r.bracket ? ' on' : '') + '"><b>' + rate + '%</b><span>' + lab + '</span></div>';
      });
      $('rate-brackets').innerHTML = br;
      if ($('rate-stale')) $('rate-stale').hidden = j.u.ok;
    }

    return j;
  }

  function todayISO() {
    var t = new Date();
    var p = function (n) { return (n < 10 ? '0' : '') + n; };
    return t.getFullYear() + '-' + p(t.getMonth() + 1) + '-' + p(t.getDate());
  }

  /* ── 공유 텍스트 ─────────────────────────────────────────────── */
  function shareText() {
    var j = judge(state);
    var r = j.rent;
    var uTxt = j.u.ok ? '가능 — 소득 여유 ' + won(j.u.incomeMargin) + ' · 자산 여유 ' + won(j.u.assetMargin)
      : '문턱 초과 — ' + [!j.u.incomeOk ? '소득 ' + won(-j.u.incomeMargin) + ' 초과' : '', !j.u.assetOk ? '자산 ' + won(-j.u.assetMargin) + ' 초과' : ''].filter(function (s) { return s; }).join(' · ');
    var iTxt = j.i.ok ? '가능' : '초과 — ' + [!j.i.incomeOk ? '소득 ' + won(-j.i.incomeMargin) + ' 초과' : '', !j.i.assetOk ? '자산 ' + won(-j.i.assetMargin) + ' 초과' : '', !j.i.carOk ? '자동차 기준 초과' : ''].filter(function (s) { return s; }).join(' · ');
    var lTxt = j.lh.ok ? '신청 가능 — 무주택자 소득·자산 기준 한시 면제, 2027년 1월 중순 첫 모집' : '무주택 아님 — 무주택자만 신청 가능';
    return '[보편문턱] 2027 보편형 공공임대 · 통합공공임대 · LH 공실 3문 판정\n' +
      '입력: ' + j.size + '인 · 월 소득 ' + num(j.incomeMan) + '만원 · 총자산 ' + manWon(j.assetMan) + ' · ' + (j.homeless ? '무주택' : '유주택') +
      (j.minors ? ' · 미성년 자녀 ' + (j.minors === 3 ? '3명 이상' : j.minors + '명') : '') + (j.youth ? ' · 청년' : '') + (j.newly ? ' · 맞벌이 신혼' : '') + '\n' +
      '① 보편형 공공임대(2027): ' + uTxt + '\n' +
      '② 통합공공임대(현행): ' + iTxt + '\n' +
      '③ LH 3개월 이상 공실: ' + lTxt + '\n' +
      '임대료율 ' + r.rate + '% (시세 ' + num(r.market) + '만원 → 월 ' + fmtMonthly(r.monthly) + ') · 거주기간 ' + r.tenure + '년 · 청년 우선 ' + (j.youth ? '해당(50% 이상)' : '해당 없음') + '\n' +
      '2027 기준 중위소득(보건복지부고시 제2026-157호) 기준 · 자산 기준 2026년 기준(2027 공고 갱신 예정) · 참고용, 최종 자격은 모집공고·사회보장정보시스템 확인 · 확인일 2026-12-22\n' +
      'https://hjj33776-lgtm.github.io/universal-rental/';
  }

  var toastTimer = null;
  function toast(msg) {
    var el = $('toast');
    if (!el) return;
    el.textContent = msg;
    el.classList.add('show');
    if (toastTimer) clearTimeout(toastTimer);
    toastTimer = setTimeout(function () { el.classList.remove('show'); }, 2400);
  }

  /* ── 체크리스트(localStorage) ─────────────────────────────────── */
  function loadChecks() {
    try {
      var a = JSON.parse(localStorage.getItem(CHECK_KEY) || '[]');
      return Array.isArray(a) ? a : [];
    } catch (e) { return []; }
  }
  function saveChecks(arr) {
    try { localStorage.setItem(CHECK_KEY, JSON.stringify(arr)); } catch (e) { /* 저장 불가 환경 무시 */ }
  }
  function renderCheckProgress() {
    var boxes = qsa('#checklist input[type=checkbox]');
    var done = boxes.filter(function (b) { return b.checked; }).length;
    if ($('cl-count')) $('cl-count').textContent = done + ' / ' + CHECK_TOTAL + ' 완료';
    if ($('cl-bar-i')) $('cl-bar-i').style.width = Math.round(done / CHECK_TOTAL * 100) + '%';
  }
  function initChecks() {
    var saved = loadChecks();
    qsa('#checklist input[type=checkbox]').forEach(function (b, i) {
      b.checked = saved.indexOf(i) >= 0;
      b.addEventListener('change', function () {
        var arr = [];
        qsa('#checklist input[type=checkbox]').forEach(function (x, k) { if (x.checked) arr.push(k); });
        saveChecks(arr);
        renderCheckProgress();
      });
    });
    if ($('cl-reset')) $('cl-reset').addEventListener('click', function () {
      qsa('#checklist input[type=checkbox]').forEach(function (x) { x.checked = false; });
      saveChecks([]);
      renderCheckProgress();
    });
    renderCheckProgress();
  }

  /* ── 바인딩 ──────────────────────────────────────────────────── */
  function bind() {
    var radio = function (attr, key, cast) {
      qsa('.opt[data-' + attr + ']').forEach(function (b) {
        b.addEventListener('click', function () {
          state[key] = cast ? cast(b.getAttribute('data-' + attr)) : b.getAttribute('data-' + attr);
          render();
        });
      });
    };
    radio('size', 'size', function (v) { return Number(v); });
    radio('minors', 'minors', function (v) { return Number(v); });
    radio('youth', 'youth');
    radio('newly', 'newly');
    radio('homeless', 'homeless');
    radio('car', 'car');

    var numBind = function (id, key, lo, hi) {
      var el = $(id);
      if (!el) return;
      el.addEventListener('input', function () {
        var n = numOr(this.value, state[key]);
        if (n < lo) n = lo;
        if (hi !== undefined && n > hi) n = hi;
        state[key] = n;
        render();
      });
      el.addEventListener('blur', function () { this.value = state[key]; });
    };
    numBind('income', 'income', 0);
    numBind('assets', 'assets', 0);
    numBind('market', 'market', 0);

    qsa('.qchip[data-income]').forEach(function (b) {
      b.addEventListener('click', function () { state.income = Number(b.getAttribute('data-income')); render(); });
    });
    qsa('.qchip[data-assets]').forEach(function (b) {
      b.addEventListener('click', function () { state.assets = Number(b.getAttribute('data-assets')); render(); });
    });
    qsa('.qchip[data-market]').forEach(function (b) {
      b.addEventListener('click', function () { state.market = Number(b.getAttribute('data-market')); render(); });
    });

    if ($('reset')) $('reset').addEventListener('click', function () {
      state = clone(DEFAULT);
      render();
      toast('기본 예시값으로 되돌렸어요');
    });
    if ($('share-btn')) $('share-btn').addEventListener('click', function () {
      var t = shareText();
      if (navigator.clipboard && navigator.clipboard.writeText) {
        navigator.clipboard.writeText(t).then(function () { toast('판정 요약을 복사했어요'); }, function () { toast('복사가 안 돼요. 화면에서 길게 눌러 복사해 주세요'); });
      } else {
        var ta = document.createElement('textarea');
        ta.value = t; document.body.appendChild(ta); ta.select();
        try { document.execCommand('copy'); toast('판정 요약을 복사했어요'); } catch (e) { toast('복사가 안 돼요'); }
        document.body.removeChild(ta);
      }
    });
    ['print-btn', 'print-btn2'].forEach(function (id) {
      if ($(id)) $(id).addEventListener('click', function () { window.print(); });
    });
    if ($('print-date')) $('print-date').textContent = todayISO();
  }

  /* ── 공개 API(자체 검증용) ───────────────────────────────────── */
  window.RentalThreshold = {
    D: D,
    judge: judge,
    state: function () { return clone(state); },
    defaultState: function () { return clone(DEFAULT); },
    median2027: median2027,
    median2026: median2026,
    rentRate: rentRate,
    tenureFor: tenureFor,
    shareText: shareText
  };

  function init() {
    bind();
    initChecks();
    render();
  }
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', init);
  else init();
})();
