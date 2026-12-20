"""Generate the synthetic complaint dataset and the seed intelligence list.

Every complaint below is invented. No real person, phone number, account or
website is described. The domains that are meant to be visited during the demo
resolve to the local replica servers in tools/serve_mock_sites.py.
"""
from __future__ import annotations

import csv
from pathlib import Path

from openpyxl import Workbook

ROOT = Path(__file__).resolve().parent.parent
OUT_DIR = ROOT / "sample_data"

HEADERS = [
    "Complaint ID", "Date of Complaint", "Category", "District", "Police Station",
    "Crime Additional Information", "Suspect Name", "Suspect Mobile", "Suspect Account",
]

COMPLAINTS = [
    ("CCW/2026/104211", "2026-12-02", "Online Financial Fraud", "Chennai", "Cyber Crime PS",
     "Complainant states that she received a WhatsApp message from +91 98765 43210 claiming to be KaviPay customer care. "
     "She was asked to open http://kavipay-secure-login.in/verify and complete KYC verification by paying Rs 499 to the UPI ID "
     "kavipay.help@okhdfcbank. She paid Rs 49,999 in three transactions after the page asked for her debit card number and CVV. "
     "The page displayed a QR code and asked her to send the payment screenshot to telegram @kavipay_support.",
     "R. Selvakumar", "+91 98765 43210", "kavipay.help@okhdfcbank"),
    ("CCW/2026/104233", "2026-12-03", "Online Financial Fraud", "Chennai", "Cyber Crime PS",
     "Second complaint about the same fake KaviPay KYC page. Complainant opened kavipay-secure-login.in from a link forwarded on WhatsApp "
     "and transferred Rs 18,500 to kavipay.help@okhdfcbank. The operator contacted him from +91 90000 11111 and asked him to install a "
     "screen sharing app. He later found the Instagram profile instagram.com/kavipay.official advertising the same verification.",
     "Unknown", "+91 90000 11111", "kavipay.help@okhdfcbank"),
    ("CCW/2026/104240", "2026-12-03", "Online Financial Fraud", "Coimbatore", "Cyber Crime PS",
     "Complainant reports that the website https://kavipay-secure-login.in collected her card details and OTP. She was shown a fake "
     "'RBI regulated' badge. Loss of Rs 32,000. The site redirected to a payment page that displayed the beneficiary name R. Selvakumar.",
     "R. Selvakumar", "", "kavipay.help@okhdfcbank"),
    ("CCW/2026/104301", "2026-12-05", "Online Financial Fraud", "Madurai", "Cyber Crime PS",
     "Instant loan fraud. Complainant applied on quickcash-loan-apply.in after seeing an advertisement. He was told his Rs 2,00,000 loan "
     "was approved and asked to pay a processing fee of Rs 1,999 to the UPI ID 9876543210@ybl. After payment the website stopped responding. "
     "The operator then demanded an Amazon gift card of Rs 1,999 before releasing the loan.",
     "A. Murugan", "+91 90000 11111", "9876543210@ybl"),
    ("CCW/2026/104322", "2026-12-06", "Online Financial Fraud", "Salem", "Cyber Crime PS",
     "Complainant paid the processing fee demanded on quickcash-loan-apply.in in USDT to wallet TQ5dN3sK8xLpR2vYbW7cM4hJ6fG9aE1zXk "
     "after the site said UPI was temporarily unavailable. Loss Rs 12,000. Contact was through telegram @quickcash_loans.",
     "Unknown", "", "TQ5dN3sK8xLpR2vYbW7cM4hJ6fG9aE1zXk"),
    ("CCW/2026/104355", "2026-12-07", "Online Shopping Fraud", "Tiruchirappalli", "Cyber Crime PS",
     "Complainant saw an iPhone offer on chennaimart-offer.in at 70 percent discount. The Buy Now button redirected to a payment page that "
     "displayed the UPI ID 9876543210@ybl and the beneficiary name A. Murugan. He transferred Rs 24,999 and received no product. "
     "Seller claimed GSTIN was pending.",
     "A. Murugan", "+91 90000 11111", "9876543210@ybl"),
    ("CCW/2026/104401", "2026-12-08", "Online Financial Fraud", "Chennai", "Cyber Crime PS",
     "Electricity bill scam. Complainant received an SMS saying his power connection would be disconnected and was asked to call +91 90000 11111. "
     "He was directed to tneb-bill-pay.in and paid Rs 9,800 to tneb.pay@paytm. The page displayed a QR code with no beneficiary details.",
     "Unknown", "+91 90000 11111", "tneb.pay@paytm"),
    ("CCW/2026/104418", "2026-12-08", "Online Financial Fraud", "Vellore", "Cyber Crime PS",
     "Same electricity disconnection scam. Complainant paid Rs 4,999 through the QR code on tneb-bill-pay.in. He was told the amount "
     "would be adjusted against his next bill. No receipt was issued.",
     "Unknown", "", "tneb.pay@paytm"),
    ("CCW/2026/104450", "2026-12-09", "Online Job Fraud", "Kanchipuram", "Cyber Crime PS",
     "Complainant was contacted on telegram @tnjobs_hr with a work-from-home offer. He was asked to register on tnjobs-apply.in and pay "
     "Rs 2,500 to tnjobs.hr@ybl for an ID card. After payment he was added to a telegram group that demanded further payments.",
     "Unknown", "", "tnjobs.hr@ybl"),
    ("CCW/2026/104477", "2026-12-10", "Online Investment Fraud", "Chennai", "Cyber Crime PS",
     "Investment fraud. Complainant was shown a trading dashboard on kavipay-invest.in promising 8 percent daily returns. He transferred "
     "Rs 1,50,000 in four instalments to a wallet address 1BoatSLRHtKNngkdXEeobR76b53LETtpyT and to UPI kavipay.help@okhdfcbank. "
     "Withdrawal requests were rejected.",
     "Unknown", "", "1BoatSLRHtKNngkdXEeobR76b53LETtpyT"),
    ("CCW/2026/104501", "2026-12-10", "Online Financial Fraud", "Tirunelveli", "Cyber Crime PS",
     "Complainant checked his KaviPay wallet on the genuine site kavipay.in and found a Rs 499 debit he did not make. He had earlier entered "
     "his details on a page shared by an unknown contact that looked similar to the KaviPay site.",
     "Unknown", "", ""),
    ("CCW/2026/104522", "2026-12-11", "Online Financial Fraud", "Chennai", "Cyber Crime PS",
     "Customer care impersonation. Complainant searched for a KaviPay helpline and called +91 90000 11111. He was asked to email his card "
     "photograph to help@kavipay-support.co.in and to share the OTP. Rs 21,400 was debited.",
     "Unknown", "+91 90000 11111", ""),
    ("CCW/2026/104544", "2026-12-12", "Online Financial Fraud", "Erode", "Cyber Crime PS",
     "Complainant downloaded the genuine Nalla Loan app from nallaloan.in but was directed by a search advertisement to nallaloan-apply.in, "
     "which collected an advance fee of Rs 3,500 to the UPI ID 9876543210@ybl. No loan was disbursed.",
     "A. Murugan", "", "9876543210@ybl"),
    ("CCW/2026/104577", "2026-12-13", "Online Financial Fraud", "Chennai", "Cyber Crime PS",
     "Complainant joined a telegram channel t.me/quickcash_loans_official that promised instant loans. The channel administrator, "
     "@quickcash_loans, asked for a refundable deposit in USDT and shared the website quickcash-loan-apply.in. Loss Rs 8,000.",
     "Unknown", "", "TQ5dN3sK8xLpR2vYbW7cM4hJ6fG9aE1zXk"),
    ("CCW/2026/104590", "2026-12-13", "Online Financial Fraud", "Chennai", "Cyber Crime PS",
     "", "Unknown", "", ""),
]

INTEL = [
    ("kavipay.in", "whitelist", "Internal verification", "Genuine KaviPay wallet domain, confirmed with the company", "Verified 2026-11-20"),
    ("nallaloan.in", "whitelist", "Internal verification", "Genuine Nalla Loan NBFC domain", "Verified 2026-11-22"),
    ("chennaimart.in", "whitelist", "Internal verification", "Genuine ChennaiMart e-commerce domain", "Verified 2026-11-25"),
    ("example.com", "whitelist", "IANA reserved", "Reserved documentation domain, used as a benign control", ""),
    ("kavipay-secure-login.in", "watchlist", "Internal complaint register", "Reported in two complaints in December 2026, under monitoring", "First seen 2026-12-02"),
    ("quickcash-loan-apply.in", "blacklist", "Demo threat feed (imported CSV)", "Loan-fee fraud cluster, 41 complaints nationally", "Feed dated 2026-12-01"),
    ("tneb-bill-pay.in", "actioned", "Internal action register", "Blocking notice issued under Section 79(3)(b) on 2026-11-28", "Notice ref CCW/BLOCK/2026/1187"),
    ("tnjobs-apply.in", "watchlist", "Internal complaint register", "Job registration fee scam, two complaints", ""),
    ("pay-secure-checkout.in", "blacklist", "Demo threat feed (imported CSV)", "Payment collection page reused across UPI fraud clusters", "Feed dated 2026-12-01"),
    ("kavipay-invest.in", "reported", "Internal complaint register", "Investment dashboard impersonating KaviPay", ""),
]


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    workbook = Workbook()
    sheet = workbook.active
    sheet.title = "Complaints"
    sheet.append(["NCRP Daily Complaint Extract - SYNTHETIC SAMPLE DATA"])
    sheet.append(["Generated for the PatrolLens prototype. Not real complaint data."])
    sheet.append([])
    sheet.append(HEADERS)
    for row in COMPLAINTS:
        sheet.append(list(row))
    widths = [20, 16, 24, 16, 18, 110, 18, 18, 34]
    for index, width in enumerate(widths, start=1):
        sheet.column_dimensions[chr(64 + index)].width = width
    xlsx_path = OUT_DIR / "ncrp_complaints_sample.xlsx"
    workbook.save(xlsx_path)

    intel_path = OUT_DIR / "known_domains.csv"
    with open(intel_path, "w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle)
        writer.writerow(["domain", "status", "source", "reason", "notes"])
        writer.writerows(INTEL)

    print(f"wrote {xlsx_path} ({len(COMPLAINTS)} complaints)")
    print(f"wrote {intel_path} ({len(INTEL)} domains)")


if __name__ == "__main__":
    main()
