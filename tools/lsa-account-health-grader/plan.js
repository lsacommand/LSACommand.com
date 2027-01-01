/* Local plan rules. The grader owns scoring. This module only reads its results. */
(function (root) {
  'use strict';

  const days = [7, 14, 30];
  const levels = ['Low', 'Medium', 'High'];
  const owners = ['Agency', 'Client'];
  const sectors = ['Home services', 'Legal'];
  const limit = 40;
  const maxBytes = 256 * 1024;

  // The first two ratings are urgency and business impact, each on a 1 to 3 scale.
  function topic(title, urgency, impact, owner, metric, action, benefit, unit = 'count') {
    return { title, urgency, impact, owner, metric, action, benefit, unit };
  }

  function catalog(sector) {
    const law = sector === 'Legal';
    const bookings = law ? 'booked consultations' : 'booked jobs';
    const team = law ? 'intake team' : 'dispatch team';
    const services = law ? 'practice areas' : 'job types';
    const after = law ? 'after a matter closes, when appropriate' : 'after each completed job';
    return {
      missedCalls: topic('Missed calls and routing', 3, 3, 'Client', 'Missed calls',
        'Test the unanswered call route during and after office hours. Assign a backup to pick up before voicemail.',
        'Live coverage gives callers a chance to book on the first call.'),
      messageReply: topic('Unanswered messages or slow replies', 3, 3, 'Client', 'Average first reply (minutes)',
        'Assign the inbox to the ' + team + ' each shift and check for unanswered messages at handoff.',
        'Faster replies can turn more inquiries into ' + bookings + '.', 'decimal'),
      notifications: topic('Lead notifications', 3, 3, 'Agency', 'Leads without a notification',
        'Test instant lead notifications with the caller’s real number instead of Google’s forwarding number and extension.',
        'The ' + team + ' can call back faster without dialing through Google.'),
      coverage: topic('Service areas and ' + services, 2, 3, 'Agency', 'Out-of-scope leads',
        'Confirm the service areas and ' + services + ' the client accepts. Remove unwanted coverage with approval.',
        'More of the budget can reach people the client can serve.'),
      keywords: topic('Irrelevant inquiries', 2, 3, 'Agency', 'Irrelevant inquiries',
        'Group irrelevant inquiries by the ' + services + ' requested. Compare them with the ' + services + ' and service areas enabled for the client, and adjust those settings with approval. Performance Max campaigns with pay-per-lead goals do not currently support negative keywords.',
        'Matching enabled services to what the client accepts can reduce irrelevant inquiries.'),
      reviewAsks: topic('Review follow-up', 2, 2, 'Client', 'Review requests sent',
        'Send a neutral review request ' + after + '.',
        'More genuine reviews can help the client rank higher in LSA.'),
      ratedShare: topic('Lead surveys', 2, 2, 'Agency', 'Leads rated (%)',
        'Complete “Rate this lead” surveys with accurate feedback on lead quality.',
        'Feedback can help Google match better leads and consider eligible bad leads for a credit. Google decides credits.', 'percent'),
      outcomes: topic('Conversion tracking', 2, 3, 'Client', law ? 'Booked consultations' : 'Booked jobs',
        'Match LSA inquiries to ' + bookings + ' in the client’s records.',
        'The agency can show which leads became ' + bookings + ' and calculate cost per booking when spend is known.'),
      rank: topic('Rank and competitors', 2, 2, 'Agency', 'LSA position',
        'Compare the same search and location with nearby competitors, then document differences in services and reviews.',
        'The client can see which visibility gaps deserve attention first.', 'position'),
      profile: topic('Profile bio and photos', 1, 1, 'Agency', 'Missing profile elements',
        'Check the business description and photos. Complete missing details with approved material.',
        'Prospects can tell whether the provider fits their needs.'),
      answerRate: topic('Live call answer rate', 3, 3, 'Client', 'Calls answered live (%)',
        'Compare call logs with staff shifts and arrange live backup during uncovered periods.',
        'More callers can reach the ' + team + ' while they are ready to book.', 'percent'),
      speed: topic('Calls answered within 30 seconds', 3, 3, 'Client', 'Calls answered within 30 seconds (%)',
        'Time the call path and shorten delays before the backup line rings.',
        'A shorter wait gives callers less reason to hang up.', 'percent'),
      cost: topic('Estimated missed-lead cost', 2, 3, 'Agency', 'Estimated missed-lead cost (USD)',
        'Review the audit estimate against missed inquiries and documented booking values.',
        'The client can weigh coverage costs against potential missed revenue.', 'decimal'),
      contactOptions: topic('Message and booking options', 2, 2, 'Agency', 'Active contact options',
        'Enable supported message and booking options once staff can handle them.',
        'Prospects can reach the business outside phone hours.'),
      disputes: topic('Charged lead review', 2, 2, 'Agency', 'Charged leads reviewed',
        'Review charged leads weekly and use “Rate this lead” to flag poor matches.',
        'Google can consider eligible bad leads for credit. Google decides credits. Manual disputes are unavailable for accounts moved into Google Ads.'),
      ratingVsComp: topic('Star rating compared with competitors', 1, 2, 'Client', 'Star rating (out of 5)',
        'Review recurring complaints with staff and address the most common service gap.',
        'Resolving recurring problems can improve customer experience and future ratings.', 'stars'),
      reviewsVsComp: topic('Review count compared with competitors', 1, 2, 'Agency', 'Published reviews',
        'Compare review counts for the same search and check that the review link works.',
        'An easier review process can help the client build reviews and rank higher in LSA.'),
      verification: topic('Verification status', 3, 2, 'Client', 'Outstanding checks',
        'Check the account for pending or expired requirements and provide requested documents.',
        'Current verification helps protect ad eligibility.'),
      hours: topic('Staffed hours and ad schedule', 3, 3, 'Agency', 'Missed calls during advertised hours',
        'Compare advertised hours with staffing. Correct the schedule or arrange backup coverage.',
        'Callers are more likely to reach someone during advertised hours.'),
      weeklyLeads: topic('Weekly lead volume', 2, 2, 'Agency', 'Average leads per week',
        'Review weekly volume, coverage and budget with the client before adjusting spend.',
        'The agency can match lead volume to the client’s capacity and budget.', 'decimal'),
      bidMode: topic('Bidding settings', 1, 2, 'Agency', 'Days since bid review',
        'Review the available bid strategy and compare costs with ' + bookings + '.',
        'The agency can judge spending against bookings instead of inquiries alone.')
    };
  }

  const routing = ['missedCalls', 'messageReply', 'notifications', 'answerRate', 'speed', 'hours'];
  function priority(item) {
    // A live intake failure always comes first, even against a high-rated profile edit.
    const urgent = item.urgency === 3 && routing.includes(item.type);
    const weight = 2 * item.urgency + item.impact;
    return { day: urgent || weight >= 8 ? 7 : weight >= 5 ? 14 : 30,
      rank: (urgent ? 100 : 0) + weight * 10 + item.urgency };
  }

  function schedule(items) {
    return items.map((item, index) => ({ item, index, ...priority(item) }))
      .sort((a, b) => b.rank - a.rank || a.index - b.index);
  }

  function today(date = new Date()) {
    return [date.getFullYear(), String(date.getMonth() + 1).padStart(2, '0'),
      String(date.getDate()).padStart(2, '0')].join('-');
  }
  function validDate(value) {
    if (typeof value !== 'string' || !/^[1-9]\d{3}-\d\d-\d\d$/.test(value) || value > '9999-12-01') return false;
    const date = new Date(value + 'T00:00:00Z');
    return Number.isFinite(date.getTime()) && date.toISOString().slice(0, 10) === value;
  }
  function due(start, day) {
    const date = new Date(start + 'T00:00:00Z');
    date.setUTCDate(date.getUTCDate() + day);
    return date.toISOString().slice(0, 10);
  }

  function blank(sector = sectors[0]) {
    return { format: 'lsa-action-plan', version: 1, source: 'audit', example: false,
      agency: '', client: '', sector, start: today(), items: [] };
  }

  function finding(type, note, baseline = null) {
    const { urgency, impact, owner } = catalog(sectors[0])[type];
    return { type, note, urgency, impact, owner, baseline, followUp: null };
  }

  // Option text comes from the selected grader labels. A reply range or a
  // comparison is evidence, never a measured average, rating or count.
  function transfer(result, answers, defaults, labels) {
    const plan = blank();
    plan.source = 'grader';
    plan.example = result.items.every(({ key }) => answers[key] === defaults[key]);
    const numeric = {
      answerRate: answers.answerRate + '% of calls answered live.',
      ratedShare: answers.ratedShare + '% of last month’s leads rated.',
      weeklyLeads: answers.weeklyLeads + ' leads per week on average.'
    };
    plan.items = result.items.filter(item => item.lost > 0.05).map(({ key }) =>
      Object.hasOwn(numeric, key) ? finding(key, numeric[key], answers[key]) : finding(key, labels[key]));
    return plan;
  }

  function sample(sector) {
    const law = sector === 'Legal';
    const plan = blank(sector);
    plan.example = true;
    plan.agency = 'Example Agency';
    plan.client = law ? 'Example Family Law' : 'Example Plumbing';
    plan.items = [
      finding('profile', law ? 'The bio omits family law.' : 'The profile has no photos of completed work.'),
      finding('outcomes', law ? 'Intake records omit consultation outcomes.' : 'Dispatch records omit job bookings.'),
      finding('missedCalls', law ? 'New case inquiries reach voicemail during lunch.' : 'Emergency calls ring out after hours.'),
      finding('keywords', law ? 'Intake receives requests for tax representation.' : 'Commercial repair leads reach a residential crew.'),
      finding('reviewAsks', law ? 'There is no review step when a matter closes.' : 'The crew has no review link after a job.')
    ];
    return plan;
  }

  function bounds(unit) {
    const decimal = ['percent', 'stars', 'decimal'].includes(unit);
    return { min: unit === 'position' ? 1 : 0,
      max: unit === 'percent' ? 100 : unit === 'stars' ? 5 : Number.MAX_SAFE_INTEGER,
      step: decimal ? 'any' : 1 };
  }
  function validMeasurement(value, unit) {
    const { min, max, step } = bounds(unit);
    return value === null || (Number.isFinite(value) && value >= min && value <= max &&
      (step === 'any' || Number.isInteger(value)));
  }
  function measure(value, unit) {
    return value === null ? 'Unknown' : String(value) + (unit === 'percent' ? '%' : '');
  }
  function exactKeys(obj, keys) {
    return obj && typeof obj === 'object' && !Array.isArray(obj) &&
      Object.keys(obj).length === keys.length && keys.every(key => Object.hasOwn(obj, key));
  }
  function safeText(value, length) {
    return typeof value === 'string' && value.length <= length && !/[\x00-\x1f\x7f-\x9f\u202a-\u202e\u2066-\u2069]/.test(value);
  }
  function validateItems(items, sector) {
    if (!Array.isArray(items) || items.length > limit) throw new Error('Use a list of up to ' + limit + ' findings.');
    const topics = catalog(sector);
    const keys = Object.keys(finding('profile', ''));
    items.forEach((item, index) => {
      const fail = message => { throw new Error('Finding ' + (index + 1) + ' needs ' + message + '.'); };
      if (!exactKeys(item, keys) || typeof item.type !== 'string' || !Object.hasOwn(topics, item.type) ||
        !safeText(item.note, 400) || !item.note.trim()) fail('a recognized topic and an observation of 1 to 400 characters');
      if (!owners.includes(item.owner) || ![1, 2, 3].includes(item.urgency) || ![1, 2, 3].includes(item.impact)) {
        fail('a valid owner, urgency and impact');
      }
      for (const key of ['baseline', 'followUp']) {
        if (!validMeasurement(item[key], topics[item.type].unit)) fail('a valid measurement or null for unknown');
      }
    });
  }
  function validate(plan) {
    if (!exactKeys(plan, Object.keys(blank())) || plan.format !== 'lsa-action-plan' || plan.version !== 1 ||
      !['audit', 'grader'].includes(plan.source) || typeof plan.example !== 'boolean') {
      throw new Error('Choose a version 1 JSON file saved by this action plan builder.');
    }
    if (!sectors.includes(plan.sector) || !safeText(plan.agency, 90) || !safeText(plan.client, 90) || !validDate(plan.start)) {
      throw new Error('Check the client type, names (up to 90 characters) and plan start date.');
    }
    validateItems(plan.items, plan.sector);
    return plan;
  }

  function parse(text) {
    if (typeof text !== 'string' || text.length > maxBytes) throw new Error('Choose a JSON plan up to 256 KB.');
    let value;
    try { value = JSON.parse(text); } catch { throw new Error('This file is not valid JSON. Open a saved plan file.'); }
    return validate(value);
  }

  const api = { days, levels, owners, sectors, limit, maxBytes, catalog, schedule, validDate, due, blank,
    finding, transfer, sample, bounds, measure, validateItems, validate, parse };
  if (typeof module === 'object' && module.exports) module.exports = api;
  else root.LSAPlan = api;
})(this);
