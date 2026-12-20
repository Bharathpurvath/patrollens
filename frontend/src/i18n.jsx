// Bilingual interface strings.
//
// Scope, stated plainly: this covers the interface chrome — navigation, section
// headings, table headers, buttons, status words and the risk levels. The
// evidence itself (complaint narratives, page text, flag reasons, notices) stays
// in the language it was recorded in, because translating a captured sentence
// would break its value as evidence.

import React, { createContext, useContext, useEffect, useState } from 'react'

export const STRINGS = {
  'app.name': { en: 'PatrolLens', ta: 'PatrolLens' },
  'app.tagline': {
    en: 'Cyber Patrolling & Digital Intelligence console',
    ta: 'இணையக் கண்காணிப்பு மற்றும் எண்மத் தகவல் நிலையம்'
  },
  'nav.queue': { en: 'Patrolling queue', ta: 'கண்காணிப்பு வரிசை' },
  'nav.complaints': { en: 'Complaints', ta: 'புகார்கள்' },
  'nav.alerts': { en: 'Monitoring', ta: 'கண்காணிப்பு எச்சரிக்கைகள்' },
  'nav.infrastructure': { en: 'Infrastructure', ta: 'தகவல் கட்டமைப்பு' },
  'nav.audit': { en: 'Audit log', ta: 'தணிக்கைப் பதிவு' },
  'nav.users': { en: 'Accounts', ta: 'கணக்குகள்' },
  'nav.signOut': { en: 'Sign out', ta: 'வெளியேறு' },
  'nav.role': { en: 'Reviewing officer', ta: 'ஆய்வு அதிகாரி' },
  'footer.note': {
    en: 'Every score is decision support. Human verification is recorded before any enforcement action.',
    ta: 'ஒவ்வொரு மதிப்பீடும் முடிவெடுப்பதற்கான உதவி மட்டுமே. நடவடிக்கைக்கு முன் மனித சரிபார்ப்பு பதிவு செய்யப்படுகிறது.'
  },
  'stat.complaints': { en: 'Complaints', ta: 'புகார்கள்' },
  'stat.indicators': { en: 'Indicators', ta: 'சுட்டிகள்' },
  'stat.domains': { en: 'Websites', ta: 'இணையதளங்கள்' },
  'stat.highRisk': { en: 'High risk', ta: 'அதிக ஆபத்து' },
  'stat.pending': { en: 'Awaiting review', ta: 'ஆய்வுக்காக காத்திருப்பு' },
  'stat.alerts': { en: 'Open alerts', ta: 'திறந்த எச்சரிக்கைகள்' },
  'queue.loadSample': { en: 'Load sample dataset', ta: 'மாதிரித் தரவை ஏற்று' },
  'queue.ingest': { en: 'Ingest complaint file (.xlsx / .csv)', ta: 'புகார் கோப்பை ஏற்று (.xlsx / .csv)' },
  'queue.export': { en: 'Export consolidated records (CSV)', ta: 'ஒருங்கிணைந்த பதிவுகளை பதிவிறக்கு (CSV)' },
  'queue.col.domain': { en: 'Domain', ta: 'இணையப் பெயர்' },
  'queue.col.complaints': { en: 'Complaints', ta: 'புகார்கள்' },
  'queue.col.type': { en: 'Website type', ta: 'தள வகை' },
  'queue.col.risk': { en: 'Risk', ta: 'ஆபத்து' },
  'queue.col.level': { en: 'Level', ta: 'நிலை' },
  'queue.col.intel': { en: 'Intelligence', ta: 'தகவல் நிலை' },
  'queue.col.review': { en: 'Review', ta: 'ஆய்வு' },
  'queue.col.action': { en: 'Recommended action', ta: 'பரிந்துரைக்கப்பட்ட நடவடிக்கை' },
  'queue.empty': {
    en: 'No websites yet. Load the sample dataset or ingest a complaint file.',
    ta: 'இன்னும் தளங்கள் இல்லை. மாதிரித் தரவை ஏற்று அல்லது புகார் கோப்பை உள்ளிடு.'
  },
  'queue.recapture': { en: 'Re-capture', ta: 'மீண்டும் பதிவு' },
  'detail.back': { en: 'Back to queue', ta: 'வரிசைக்குத் திரும்பு' },
  'detail.recapture': { en: 'Re-capture evidence', ta: 'ஆதாரத்தை மீண்டும் பதிவு செய்' },
  'detail.notice': { en: 'Draft 79(3)(b) notice', ta: '79(3)(b) அறிவிப்பு வரைவு' },
  'detail.riskComposition': { en: 'Risk composition', ta: 'ஆபத்து கூறுகள்' },
  'detail.action': { en: 'Recommended action', ta: 'பரிந்துரைக்கப்பட்ட நடவடிக்கை' },
  'detail.evidence': { en: 'Evidence captured', ta: 'பதிவு செய்யப்பட்ட ஆதாரம்' },
  'detail.flags': { en: 'Red flags that fired', ta: 'தூண்டப்பட்ட எச்சரிக்கைகள்' },
  'detail.payment': { en: 'Payment intelligence', ta: 'பணப் பரிவர்த்தனை தகவல்' },
  'detail.complaints': { en: 'Complaints naming this domain', ta: 'இந்த தளத்தைக் குறிப்பிடும் புகார்கள்' },
  'detail.links': { en: 'Shared indicators (cross-case links)', ta: 'பகிரப்பட்ட சுட்டிகள் (வழக்கு இணைப்புகள்)' },
  'detail.infrastructure': { en: 'Shared infrastructure', ta: 'பகிரப்பட்ட கட்டமைப்பு' },
  'detail.similar': { en: 'Similar known domains', ta: 'ஒத்த தெரிந்த தளங்கள்' },
  'detail.review': { en: 'Human verification', ta: 'மனித சரிபார்ப்பு' },
  'detail.notices': { en: 'Draft notices', ta: 'வரைவு அறிவிக்கைகள்' },
  'detail.history': { en: 'Capture history & alerts', ta: 'பதிவு வரலாறு மற்றும் எச்சரிக்கைகள்' },
  'review.confirm': { en: 'Confirm classification', ta: 'வகைப்பாட்டை உறுதி செய்' },
  'review.examine': { en: 'Requires further examination', ta: 'மேலும் ஆய்வு தேவை' },
  'review.reject': { en: 'Reject classification', ta: 'வகைப்பாட்டை நிராகரி' },
  'review.benign': { en: 'Mark benign / false positive', ta: 'பாதிப்பில்லை எனக் குறி' },
  'risk.low': { en: 'Low', ta: 'குறைவு' },
  'risk.medium': { en: 'Medium', ta: 'நடுத்தரம்' },
  'risk.high': { en: 'High', ta: 'அதிகம்' },
  'risk.critical': { en: 'Critical', ta: 'மிக அதிகம்' },
  'monitor.run': { en: 'Run monitoring check now', ta: 'கண்காணிப்பை இப்போது இயக்கு' },
  'monitor.feeds': { en: 'Refresh threat feeds', ta: 'அச்சுறுத்தல் தரவைப் புதுப்பி' },
  'login.username': { en: 'Username', ta: 'பயனர் பெயர்' },
  'login.password': { en: 'Password', ta: 'கடவுச்சொல்' },
  'login.signIn': { en: 'Sign in', ta: 'உள்நுழை' },
  'login.signingIn': { en: 'Signing in…', ta: 'உள்நுழைகிறது…' },
  'type.phishing': { en: 'Phishing website', ta: 'ஃபிஷிங் தளம்' },
  'type.fake_investment': { en: 'Fake investment / trading website', ta: 'மோசடி முதலீட்டு / டிரேடிங் தளம்' },
  'type.fake_loan': { en: 'Fake loan website', ta: 'மோசடி கடன் தளம்' },
  'type.fake_job': { en: 'Fake job / recruitment website', ta: 'மோசடி வேலைவாய்ப்பு தளம்' },
  'type.fake_ecommerce': { en: 'Fake e-commerce website', ta: 'மோசடி இ-காமர்ஸ் தளம்' },
  'type.fake_customer_care': { en: 'Fake customer-care website', ta: 'மோசடி வாடிக்கையாளர் சேவை தளம்' },
  'type.fake_utility': { en: 'Fake utility / government payment website', ta: 'மோசடி மின்சாரம் / அரசு கட்டண தளம்' },
  'type.crypto_scam': { en: 'Cryptocurrency scam website', ta: 'கிரிப்டோ மோசடி தளம்' },
  'type.benign': { en: 'Benign / legitimate website', ta: 'பாதிப்பில்லாத / சட்டபூர்வ தளம்' },
  'type.undetermined': { en: 'Suspicious website - category undetermined', ta: 'சந்தேகத்திற்குரிய தளம் - வகை தெரியவில்லை' },
  'intel.blacklist': { en: 'Blacklisted', ta: 'கருப்புப் பட்டியலில்' },
  'intel.reported': { en: 'Previously reported', ta: 'முன்பு புகாரளிக்கப்பட்டது' },
  'intel.watchlist': { en: 'Under monitoring', ta: 'கண்காணிப்பில்' },
  'intel.actioned': { en: 'Previously actioned', ta: 'முன்பு நடவடிக்கை எடுக்கப்பட்டது' },
  'intel.whitelist': { en: 'Whitelisted / benign', ta: 'அனுமதிப் பட்டியல் / பாதிப்பில்லை' },
  'intel.new': { en: 'New', ta: 'புதியது' },
  'reviewState.pending': { en: 'pending', ta: 'நிலுவையில்' },
  'reviewState.confirmed': { en: 'confirmed', ta: 'உறுதி செய்யப்பட்டது' },
  'reviewState.rejected': { en: 'rejected', ta: 'நிராகரிக்கப்பட்டது' },
  'reviewState.requires_examination': { en: 'requires further examination', ta: 'மேலும் ஆய்வு தேவை' },
  'reviewState.benign': { en: 'benign', ta: 'பாதிப்பில்லை' },
  'reviewState.not_required': { en: 'not required', ta: 'தேவையில்லை' },
  'action.block': { en: 'Block and issue notice', ta: 'தடுத்து அறிவிப்பு விடு' },
  'action.verify': { en: 'Verify', ta: 'சரிபார்' },
  'action.monitor': { en: 'Monitor', ta: 'கண்காணி' },
  'action.none': { en: 'No action (whitelisted)', ta: 'நடவடிக்கை தேவையில்லை (அனுமதிப் பட்டியல்)' },
  'value.notAvailable': { en: 'not available', ta: 'கிடைக்கவில்லை' },
  'value.notExamined': { en: 'not examined', ta: 'ஆய்வு செய்யப்படவில்லை' },
  'value.notResolved': { en: 'not resolved', ta: 'தீர்க்கப்படவில்லை' },
  'value.notReachable': { en: 'not reachable', ta: 'அணுக முடியவில்லை' },
  'value.noSnapshot': { en: 'no snapshot', ta: 'நிழற்படம் இல்லை' },
  'value.na': { en: 'n/a', ta: 'பொருந்தாது' },
  'value.notAssessed': { en: 'not assessed', ta: 'மதிப்பிடப்படவில்லை' },

  'detail.redFlagsPill': { en: 'red flags', ta: 'சிவப்புக் குறிகள்' },
  'detail.intelligencePill': { en: 'intelligence', ta: 'தகவல் நிலை' },
  'detail.reviewPill': { en: 'review', ta: 'மதிப்பாய்வு' },
  'detail.demoReplica': { en: 'demo replica capture', ta: 'மாதிரி நகல் பதிவு' },
  'detail.notEvaluated': { en: 'not evaluated', ta: 'மதிப்பிடப்படவில்லை' },
  'detail.flagsLine': { en: 'red flags out of the criteria that could be evaluated.', ta: 'சிவப்புக் குறிகள், மதிப்பிடக்கூடிய அளவுகோல்களில்.' },
  'detail.confidence': { en: 'Classification confidence', ta: 'வகைப்பாட்டு நம்பகத்தன்மை' },
  'group.domain': { en: 'domain', ta: 'தளப் பெயர்' },
  'group.content': { en: 'content', ta: 'உள்ளடக்கம்' },
  'group.payment': { en: 'payment', ta: 'பணப் பரிவர்த்தனை' },
  'group.intelligence': { en: 'intelligence', ta: 'தகவல்' },

  'detail.finalUrl': { en: 'Final URL', ta: 'இறுதி URL' },
  'detail.httpStatus': { en: 'HTTP status', ta: 'HTTP நிலை' },
  'detail.pageTitle': { en: 'Page title', ta: 'பக்கத் தலைப்பு' },
  'detail.capturedAt': { en: 'Captured at', ta: 'பதிவு செய்த நேரம்' },
  'detail.snapshot': { en: 'Snapshot SHA-256', ta: 'நிழற்பட SHA-256' },
  'detail.registrar': { en: 'Registrar', ta: 'பதிவாளர்' },
  'detail.registered': { en: 'Registered', ta: 'பதிவு தேதி' },
  'detail.hostingIp': { en: 'Hosting IP', ta: 'வழங்கும் IP' },
  'detail.certificate': { en: 'Certificate', ta: 'சான்றிதழ்' },
  'detail.captureFailure': { en: 'Capture failure', ta: 'பதிவு தோல்வி' },
  'detail.screenshot': { en: 'Screenshot', ta: 'திரைப்படம்' },
  'detail.viewScreenshot': { en: 'View captured screenshot', ta: 'பதிவு செய்த திரைப்படத்தைப் பார்' },
  'detail.noBrowser': { en: 'no headless browser on this machine', ta: 'இந்த கணினியில் headless browser இல்லை' },
  'detail.pageSnapshots': { en: 'Page snapshots', ta: 'பக்க நிழற்படங்கள்' },
  'detail.pagesVisited': { en: 'Pages visited', ta: 'பார்வையிட்ட பக்கங்கள்' },
  'detail.col.flag': { en: 'Flag', ta: 'குறி' },
  'detail.col.reason': { en: 'Reason', ta: 'காரணம்' },
  'detail.col.weight': { en: 'Weight', ta: 'எடை' },
  'detail.col.mode': { en: 'Mode', ta: 'முறை' },
  'detail.col.value': { en: 'Value', ta: 'மதிப்பு' },
  'detail.col.where': { en: 'Where it was found', ta: 'எங்கு கண்டறியப்பட்டது' },
  'detail.minScore': { en: 'Minimum score applied:', ta: 'குறைந்தபட்ச மதிப்பீடு:' },
  'detail.noComplaint': { en: 'No complaint on record.', ta: 'புகார் பதிவில் இல்லை.' },
  'detail.noSharedIndicator': { en: 'No shared indicator with another complaint.', ta: 'வேறு புகாருடன் பகிரப்பட்ட சுட்டி இல்லை.' },
  'detail.noCluster': { en: 'No shared hosting, nameserver or certificate cluster yet.', ta: 'பகிரப்பட்ட ஹோஸ்டிங், நேம்சர்வர் அல்லது சான்றிதழ் தொகுப்பு இன்னும் இல்லை.' },
  'detail.noneFound': { en: 'None found.', ta: 'எதுவும் கிடைக்கவில்லை.' },
  'detail.remarks': { en: 'Reviewer remarks', ta: 'மதிப்பாய்வாளர் குறிப்புகள்' },
  'detail.keepAi': { en: 'Keep AI classification', ta: 'AI வகைப்பாட்டை வைத்திரு' },
  'detail.reclassify': { en: 'Re-categorise, if the AI classification is wrong', ta: 'AI வகைப்பாடு தவறாக இருந்தால் மீண்டும் வகைப்படுத்து' },
  'detail.reviewNote': { en: 'A notice can only be drafted after an officer has reviewed the classification. The reviewer, time and remarks are written to the audit log.', ta: 'ஒரு அதிகாரி வகைப்பாட்டை மதிப்பாய்வு செய்த பிறகே அறிவிப்பு வரைய முடியும். மதிப்பாய்வாளர், நேரம் மற்றும் குறிப்புகள் தணிக்கைப் பதிவில் எழுதப்படும்.' },
  'detail.noNotice': { en: 'No notice drafted yet.', ta: 'இன்னும் அறிவிப்பு வரையப்படவில்லை.' },
  'detail.alerts': { en: 'Alerts', ta: 'எச்சரிக்கைகள்' },
  'detail.noAlerts': { en: 'No alerts.', ta: 'எச்சரிக்கைகள் இல்லை.' },
  'detail.loading': { en: 'Loading…', ta: 'ஏற்றுகிறது…' },
  'complaints.col.id': { en: 'Complaint', ta: 'புகார்' },
  'complaints.col.date': { en: 'Date', ta: 'தேதி' },
  'complaints.col.district': { en: 'District', ta: 'மாவட்டம்' },
  'complaints.col.indicators': { en: 'Indicators', ta: 'சுட்டிகள்' },
  'complaints.empty': { en: 'No complaints loaded yet.', ta: 'இன்னும் புகார்கள் ஏற்றப்படவில்லை.' },
  'complaints.extracted': { en: 'Extracted indicators', ta: 'பிரித்தெடுக்கப்பட்ட சுட்டிகள்' },
  'complaints.select': { en: 'Select a complaint to see what was extracted from it.', ta: 'ஒரு புகாரைத் தேர்ந்தெடுத்து அதிலிருந்து பிரித்தெடுக்கப்பட்டதைப் பாருங்கள்.' },
  'complaints.col.kind': { en: 'Kind', ta: 'வகை' },
  'complaints.col.value': { en: 'Value', ta: 'மதிப்பு' },
  'complaints.col.source': { en: 'Source in the text', ta: 'உரையில் உள்ள இடம்' },
  'audit.note': { en: 'Append-only. The application never updates or deletes an entry, including for administrators.', ta: 'சேர்க்கை மட்டும். நிர்வாகிகளுக்கும் கூட எந்தப் பதிவும் திருத்தப்படவோ நீக்கப்படவோ இல்லை.' },
  'audit.col.time': { en: 'Time', ta: 'நேரம்' },
  'audit.col.actor': { en: 'Actor', ta: 'செய்தவர்' },
  'audit.col.action': { en: 'Action', ta: 'செயல்' },
  'audit.col.object': { en: 'Object', ta: 'பொருள்' },
  'audit.col.detail': { en: 'Detail', ta: 'விவரம்' },
  'audit.empty': { en: 'Nothing logged yet.', ta: 'இன்னும் எதுவும் பதிவாகவில்லை.' },
  'alerts.col.when': { en: 'When', ta: 'எப்போது' },
  'alerts.col.domain': { en: 'Domain', ta: 'இணையப் பெயர்' },
  'alerts.col.change': { en: 'Change', ta: 'மாற்றம்' },
  'alerts.col.detail': { en: 'Detail', ta: 'விவரம்' },
  'alerts.ack': { en: 'Acknowledge', ta: 'ஒப்புக்கொள்' },
  'alerts.empty': { en: 'No open alerts. Run a monitoring check to compare each website with its last capture.', ta: 'திறந்த எச்சரிக்கைகள் இல்லை. ஒவ்வொரு தளத்தையும் அதன் கடைசி பதிவுடன் ஒப்பிட கண்காணிப்பை இயக்குங்கள்.' },
  'alerts.note': { en: 'Re-captures every medium, high and blacklisted website and reports what changed since the last capture. Feed domains are recorded with their source and confidence and are never visited.', ta: 'நடுத்தர, அதிக மற்றும் கருப்புப் பட்டியலில் உள்ள ஒவ்வொரு தளத்தையும் மீண்டும் பதிவு செய்து, கடைசி பதிவிலிருந்து என்ன மாறியது என்பதைத் தெரிவிக்கும். தரவு மூல தளங்கள் அவற்றின் மூலம் மற்றும் நம்பகத்தன்மையுடன் பதிவு செய்யப்படும்; அவை பார்வையிடப்படுவதில்லை.' },
  'infra.capture': { en: 'Capture reference set', ta: 'குறிப்புத் தொகுப்பைப் பதிவு செய்' },
  'infra.capturing': { en: 'Capturing…', ta: 'பதிவு செய்கிறது…' },
  'infra.note': { en: 'Captures example.com, example.net and example.org for infrastructure correlation only. They are never scored as suspects and never enter the queue. Needs internet; the application works without it.', ta: 'example.com, example.net, example.org ஆகியவை கட்டமைப்பு தொடர்புக்காக மட்டுமே பதிவு செய்யப்படுகின்றன. அவை சந்தேகத்திற்குரியவையாக மதிப்பிடப்படுவதில்லை, வரிசையில் சேருவதில்லை. இணையம் தேவை; இணையம் இல்லாமலும் செயலி வேலை செய்யும்.' },
  'infra.kind.ip': { en: 'Shared IP address', ta: 'பகிரப்பட்ட IP முகவரி' },
  'infra.kind.ns': { en: 'Shared nameservers', ta: 'பகிரப்பட்ட நேம்சர்வர்கள்' },
  'infra.kind.cert': { en: 'Same certificate', ta: 'ஒரே சான்றிதழ்' },
  'infra.kind.dns': { en: 'Same DNS provider (weak signal)', ta: 'ஒரே DNS வழங்குநர் (பலவீன சமிக்ஞை)' },
  'infra.col.domains': { en: 'Domains', ta: 'தளங்கள்' },
  'infra.noCluster': { en: 'No cluster on this signal yet.', ta: 'இந்த சமிக்ஞையில் இன்னும் தொகுப்பு இல்லை.' },
  'infra.domainsCaptured': { en: 'domains captured', ta: 'தளங்கள் பதிவு செய்யப்பட்டன' },
  'infra.clustersFound': { en: 'clusters found', ta: 'தொகுப்புகள் கண்டறியப்பட்டன' },
  'infra.clusterRule': { en: 'A cluster needs at least two domains on the same signal.', ta: 'ஒரு தொகுப்புக்கு ஒரே சமிக்ஞையில் குறைந்தது இரண்டு தளங்கள் தேவை.' },
  'infra.referenceCaptured': { en: 'reference domains captured', ta: 'குறிப்புத் தளங்கள் பதிவு செய்யப்பட்டன' },
  'users.col.username': { en: 'Username', ta: 'பயனர் பெயர்' },
  'users.col.name': { en: 'Name', ta: 'பெயர்' },
  'users.col.role': { en: 'Role', ta: 'பங்கு' },
  'users.col.active': { en: 'Active', ta: 'செயலில்' },
  'users.col.created': { en: 'Created', ta: 'உருவாக்கியது' },
  'users.rolesNote': { en: 'An administrator manages accounts and reads the audit log. An investigating officer does the case work and cannot manage accounts. Neither role can do the other job.', ta: 'நிர்வாகி கணக்குகளை நிர்வகித்து தணிக்கைப் பதிவைப் படிப்பார். ஆய்வு அதிகாரி வழக்குப் பணியைச் செய்வார், கணக்குகளை நிர்வகிக்க முடியாது. எந்தப் பங்கும் மற்றதன் வேலையைச் செய்ய முடியாது.' },
  'users.add': { en: 'Add an account', ta: 'கணக்கைச் சேர்' },
  'users.fullName': { en: 'Full name', ta: 'முழுப் பெயர்' },
  'users.initialPassword': { en: 'Initial password (10 characters or more)', ta: 'ஆரம்ப கடவுச்சொல் (10 எழுத்துகள் அல்லது அதற்கு மேல்)' },
  'users.create': { en: 'Create account', ta: 'கணக்கை உருவாக்கு' },
  'role.officer': { en: 'Investigating Officer', ta: 'ஆய்வு அதிகாரி' },
  'role.admin': { en: 'Administrator', ta: 'நிர்வாகி' },
}

const LangContext = createContext({ lang: 'en', setLang: () => {}, t: (key) => key })

function initialLang() {
  const fromUrl = new URLSearchParams(window.location.search).get('lang')
  if (fromUrl === 'ta' || fromUrl === 'en') return fromUrl
  return localStorage.getItem('patrollens.lang') || 'en'
}

export function LangProvider({ children }) {
  const [lang, setLangState] = useState(initialLang)

  useEffect(() => {
    localStorage.setItem('patrollens.lang', lang)
  }, [lang])

  function setLang(next) {
    setLangState(next)
  }

  function t(key) {
    const entry = STRINGS[key]
    if (!entry) return key
    return entry[lang] || entry.en
  }

  return <LangContext.Provider value={{ lang, setLang, t }}>{children}</LangContext.Provider>
}

export function useLang() {
  return useContext(LangContext)
}
