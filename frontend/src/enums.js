// Fixed vocabulary that comes back from the backend: website types, intelligence
// status, review states, recommended actions and field values.
//
// These are enums, not evidence, so they are translated with the rest of the
// interface. Recorded text - page titles, complaint narratives, snippets - is
// never passed through here: it stays in the language it was recorded in.

const KEYS = {
  // Website types (backend risk.TYPE_LABELS)
  'Phishing website': 'type.phishing',
  'Fake investment / trading website': 'type.fake_investment',
  'Fake loan website': 'type.fake_loan',
  'Fake job / recruitment website': 'type.fake_job',
  'Fake e-commerce website': 'type.fake_ecommerce',
  'Fake customer-care website': 'type.fake_customer_care',
  'Fake utility / government payment website': 'type.fake_utility',
  'Cryptocurrency scam website': 'type.crypto_scam',
  'Benign / legitimate website': 'type.benign',
  'Suspicious website - category undetermined': 'type.undetermined',

  // Intelligence status: raw codes from the queue, labels from the detail record
  blacklist: 'intel.blacklist',
  reported: 'intel.reported',
  watchlist: 'intel.watchlist',
  actioned: 'intel.actioned',
  whitelist: 'intel.whitelist',
  new: 'intel.new',
  Blacklisted: 'intel.blacklist',
  'Previously Reported': 'intel.reported',
  'Under Monitoring': 'intel.watchlist',
  'Previously Actioned': 'intel.actioned',
  'Whitelisted / Benign': 'intel.whitelist',
  New: 'intel.new',

  // Review state
  pending: 'reviewState.pending',
  confirmed: 'reviewState.confirmed',
  rejected: 'reviewState.rejected',
  requires_examination: 'reviewState.requires_examination',
  benign: 'reviewState.benign',
  not_required: 'reviewState.not_required',

  // Recommended action
  'Block and issue notice': 'action.block',
  Verify: 'action.verify',
  Monitor: 'action.monitor',
  'No action (whitelisted)': 'action.none',

  // Field values the console prints when a capture or lookup had nothing to show
  'not available': 'value.notAvailable',
  'not examined': 'value.notExamined',
  'not resolved': 'value.notResolved',
  'not reachable': 'value.notReachable',
  'no snapshot': 'value.noSnapshot',
  'n/a': 'value.na',
  'not assessed': 'value.notAssessed'
}

export function enumLabel(t, value) {
  if (value === null || value === undefined || value === '') return value
  const key = KEYS[String(value)]
  return key ? t(key) : value
}
