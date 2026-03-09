from app.database import SessionLocal, engine, Base
from app.models import (
    Customer, Document, UBORelation, Watchlist, Transaction,
    Rule, Alert, Case, CaseEvent, RegSource, Approval, AuditLog,
    Notification,
)
from datetime import datetime, timezone, timedelta
import json


def utcnow():
    return datetime.now(timezone.utc)


def seed_database():
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()

    if db.query(Customer).count() > 0:
        print("Database already seeded.")
        db.close()
        return

    now = utcnow()

    customers = [
        Customer(
            name="Alice Johnson",
            country="US",
            risk_score=20,
            kyc_status="VERIFIED",
            created_at=now - timedelta(days=60),
        ),
        Customer(
            name="Robert Chen",
            country="US",
            risk_score=30,
            kyc_status="VERIFIED",
            created_at=now - timedelta(days=55),
        ),
        Customer(
            name="Maria Garcia",
            country="US",
            risk_score=20,
            kyc_status="VERIFIED",
            created_at=now - timedelta(days=50),
        ),
        Customer(
            name="James Williams",
            country="US",
            risk_score=65,
            kyc_status="NEEDS_REVIEW",
            created_at=now - timedelta(days=45),
        ),
        Customer(
            name="Patricia Davis",
            country="US",
            risk_score=20,
            kyc_status="VERIFIED",
            created_at=now - timedelta(days=40),
        ),
        Customer(
            name="Michael Thompson",
            country="US",
            risk_score=80,
            kyc_status="NEEDS_REVIEW",
            created_at=now - timedelta(days=35),
        ),
        Customer(
            name="Jennifer Martinez",
            country="US",
            risk_score=20,
            kyc_status="VERIFIED",
            created_at=now - timedelta(days=30),
        ),
        Customer(
            name="David Wilson",
            country="US",
            risk_score=75,
            kyc_status="NEEDS_REVIEW",
            created_at=now - timedelta(days=25),
        ),
        Customer(
            name="Sarah Anderson",
            country="US",
            risk_score=20,
            kyc_status="VERIFIED",
            created_at=now - timedelta(days=20),
        ),
        Customer(
            name="Christopher Taylor",
            country="US",
            risk_score=85,
            kyc_status="NEEDS_REVIEW",
            created_at=now - timedelta(days=15),
        ),
        Customer(
            name="Karen Brown",
            country="US",
            risk_score=20,
            kyc_status="VERIFIED",
            created_at=now - timedelta(days=12),
        ),
        Customer(
            name="Daniel Lee",
            country="US",
            risk_score=25,
            kyc_status="VERIFIED",
            created_at=now - timedelta(days=8),
        ),
    ]
    db.add_all(customers)
    db.flush()

    rules = [
        Rule(
            name="structuring",
            rule_type="AML",
            version="1",
            params_json=json.dumps({
                "description": "BSA structuring detection: multiple transactions below $10,000 CTR threshold (31 USC 5324)",
                "threshold_amount": 10000,
                "window_hours": 48,
                "min_count": 3,
                "proximity_pct": 0.15,
            }),
            active=True,
        ),
        Rule(
            name="rapid-in-out",
            rule_type="AML",
            version="1",
            params_json=json.dumps({
                "description": "Rapid in-out: large inflow quickly followed by outflow indicating layering (FinCEN Advisory FIN-2021-A002)",
                "min_amount": 5000,
                "max_gap_hours": 24,
                "outflow_ratio_min": 0.80,
            }),
            active=True,
        ),
        Rule(
            name="risk-thresholds",
            rule_type="KYC",
            version="1",
            params_json=json.dumps({
                "description": "CDD/EDD risk scoring per FinCEN CDD Rule (31 CFR 1010.230)",
                "auto_approve_below": 0.30,
                "manual_review_above": 0.70,
                "high_risk_countries": ["RU", "IR", "KP", "SY", "CU", "VE", "MM", "BY"],
                "pep_weight": 0.25,
                "country_weight": 0.30,
                "document_weight": 0.20,
                "transaction_weight": 0.25,
            }),
            active=True,
        ),
        Rule(
            name="ctr-threshold",
            rule_type="AML",
            version="1",
            params_json=json.dumps({
                "description": "Currency Transaction Report required for cash transactions over $10,000 (31 CFR 1010.311)",
                "threshold_amount": 10000,
                "applies_to": "cash_or_equivalent",
                "filing_deadline_days": 15,
                "aggregation_window_hours": 24,
            }),
            active=True,
        ),
        Rule(
            name="sar-filing",
            rule_type="AML",
            version="1",
            params_json=json.dumps({
                "description": "Suspicious Activity Report filing criteria (31 CFR 1020.320)",
                "min_amount": 5000,
                "trigger_conditions": ["structuring", "rapid-in-out", "unusual_pattern", "no_business_purpose"],
                "filing_deadline_days": 30,
                "continued_activity_review_days": 90,
            }),
            active=True,
        ),
        Rule(
            name="high-value-wire",
            rule_type="AML",
            version="1",
            params_json=json.dumps({
                "description": "Wire transfer monitoring per BSA Travel Rule (31 CFR 1010.410(f))",
                "domestic_threshold": 3000,
                "international_threshold": 3000,
                "recordkeeping_threshold": 3000,
                "requires_originator_info": True,
                "requires_beneficiary_info": True,
            }),
            active=True,
        ),
        Rule(
            name="dormant-reactivation",
            rule_type="AML",
            version="1",
            params_json=json.dumps({
                "description": "Dormant account reactivation with unusual activity pattern",
                "dormancy_period_days": 180,
                "reactivation_amount_threshold": 5000,
                "alert_on_pattern_change": True,
            }),
            active=True,
        ),
        Rule(
            name="beneficial-ownership",
            rule_type="KYC",
            version="1",
            params_json=json.dumps({
                "description": "Beneficial Ownership per CTA (Corporate Transparency Act), 31 USC 5336",
                "ownership_threshold_pct": 25,
                "control_prong": True,
                "exempt_entity_types": ["public_company", "bank", "credit_union", "insurance", "registered_broker_dealer"],
                "filing_deadline_days": 30,
            }),
            active=True,
        ),
    ]
    db.add_all(rules)
    db.flush()

    watchlist = Watchlist(
        list_name="OFAC-SDN",
        version="2",
        entries_json=json.dumps([
            {"name": "Viktor Petrov", "country": "RU", "type": "individual", "source": "OFAC-SDN", "program": "RUSSIA-EO14024"},
            {"name": "Ahmad Faisal", "country": "SY", "type": "individual", "source": "OFAC-SDN", "program": "SYRIA"},
            {"name": "Kim Jong-un", "country": "KP", "type": "individual", "source": "OFAC-SDN", "program": "DPRK"},
            {"name": "Shell Corp Alpha LLC", "country": "VG", "type": "entity", "source": "OFAC-SDN", "program": "SDGT"},
            {"name": "Ivan Sidorov", "country": "RU", "type": "individual", "source": "OFAC-SDN", "program": "RUSSIA-EO14024"},
            {"name": "David Wilson", "country": "US", "type": "individual", "source": "OFAC-SDN", "program": "SDNTK"},
            {"name": "Banco de Desarrollo Nacional", "country": "VE", "type": "entity", "source": "OFAC-SDN", "program": "VENEZUELA-EO13850"},
            {"name": "Ali Hassan", "country": "IR", "type": "individual", "source": "OFAC-SDN", "program": "IRAN-EO13846"},
            {"name": "Great Wall Trading Co", "country": "CN", "type": "entity", "source": "OFAC-SDN", "program": "CMIC-EO13959"},
            {"name": "Michael Thompson", "country": "US", "type": "individual", "source": "OFAC-FSE", "program": "FSE-EO14114"},
        ]),
        created_at=now - timedelta(days=90),
    )
    db.add(watchlist)

    watchlist2 = Watchlist(
        list_name="FinCEN-314a",
        version="1",
        entries_json=json.dumps([
            {"name": "James Williams", "country": "US", "type": "individual", "source": "FinCEN-314a", "program": "SUSPICIOUS_ACTIVITY"},
            {"name": "Omega Holdings LLC", "country": "US", "type": "entity", "source": "FinCEN-314a", "program": "SUSPICIOUS_ACTIVITY"},
            {"name": "Christopher Taylor", "country": "US", "type": "individual", "source": "FinCEN-314a", "program": "SUSPICIOUS_ACTIVITY"},
        ]),
        created_at=now - timedelta(days=45),
    )
    db.add(watchlist2)

    watchlist3 = Watchlist(
        list_name="OFAC-Consolidated",
        version="1",
        entries_json=json.dumps([
            {"name": "David Wilson Trading", "country": "US", "type": "entity", "source": "OFAC-SSI", "program": "UKRAINE-EO13662"},
            {"name": "Trans-Pacific Logistics", "country": "HK", "type": "entity", "source": "OFAC-CMIC", "program": "CMIC-EO14032"},
        ]),
        created_at=now - timedelta(days=30),
    )
    db.add(watchlist3)
    db.flush()

    documents = [
        Document(
            customer_id=1, doc_type="business_registration",
            file_path="/docs/alice_biz_reg.pdf",
            extracted_json=json.dumps({"legal_name": "Alice Johnson Consulting LLC", "reg_id": "REG-2026-A1B2C3", "address": "742 Evergreen Terrace, Springfield, IL 62704", "incorporation_date": "2020-01-15"}),
            confidence_json=json.dumps({"legal_name": 0.98, "reg_id": 0.99, "address": 0.94, "incorporation_date": 0.92}),
            checksum="sha256:a1b2c3d4e5f6", created_at=now - timedelta(days=59),
        ),
        Document(
            customer_id=1, doc_type="ownership",
            file_path="/docs/alice_ownership.pdf",
            extracted_json=json.dumps({"owners": [{"name": "Alice Johnson", "ownership_pct": 100.0, "type": "person"}]}),
            confidence_json=json.dumps({"owners": 0.97}),
            checksum="sha256:a1b2c3d4e5f7", created_at=now - timedelta(days=59),
        ),
        Document(
            customer_id=1, doc_type="id_proof",
            file_path="/docs/alice_id.pdf",
            extracted_json=json.dumps({"name": "Alice Marie Johnson", "dob": "1990-03-15", "id_number": "ID-J1234567"}),
            confidence_json=json.dumps({"name": 0.99, "dob": 0.96, "id_number": 0.99}),
            checksum="sha256:b2c3d4e5f6a1", created_at=now - timedelta(days=59),
        ),
        Document(
            customer_id=2, doc_type="business_registration",
            file_path="/docs/robert_biz_reg.pdf",
            extracted_json=json.dumps({"legal_name": "Chen Import-Export Inc", "reg_id": "REG-2026-C12345", "address": "1200 Pacific Ave, San Francisco, CA 94115", "incorporation_date": "2019-06-01"}),
            confidence_json=json.dumps({"legal_name": 0.97, "reg_id": 0.99, "address": 0.91, "incorporation_date": 0.93}),
            checksum="sha256:c3d4e5f6a1b2", created_at=now - timedelta(days=54),
        ),
        Document(
            customer_id=2, doc_type="ownership",
            file_path="/docs/robert_ownership.pdf",
            extracted_json=json.dumps({"owners": [{"name": "Robert Chen", "ownership_pct": 70.0, "type": "person"}, {"name": "Wei Chen", "ownership_pct": 30.0, "type": "person"}]}),
            confidence_json=json.dumps({"owners": 0.93}),
            checksum="sha256:c3d4e5f6a1b3", created_at=now - timedelta(days=54),
        ),
        Document(
            customer_id=2, doc_type="id_proof",
            file_path="/docs/robert_id.pdf",
            extracted_json=json.dumps({"name": "Robert Wei Chen", "dob": "1985-07-22", "id_number": "ID-C12345678"}),
            confidence_json=json.dumps({"name": 0.97, "dob": 0.95, "id_number": 0.98}),
            checksum="sha256:d4e5f6a1b2c3", created_at=now - timedelta(days=53),
        ),
        Document(
            customer_id=3, doc_type="business_registration",
            file_path="/docs/maria_biz_reg.pdf",
            extracted_json=json.dumps({"legal_name": "Garcia Design Studio", "reg_id": "REG-2026-G98765", "address": "456 Oak Lane, Houston, TX 77001", "incorporation_date": "2021-03-10"}),
            confidence_json=json.dumps({"legal_name": 0.96, "reg_id": 0.99, "address": 0.94, "incorporation_date": 0.95}),
            checksum="sha256:e5f6a1b2c3d4", created_at=now - timedelta(days=49),
        ),
        Document(
            customer_id=3, doc_type="ownership",
            file_path="/docs/maria_ownership.pdf",
            extracted_json=json.dumps({"owners": [{"name": "Maria Garcia", "ownership_pct": 100.0, "type": "person"}]}),
            confidence_json=json.dumps({"owners": 0.96}),
            checksum="sha256:e5f6a1b2c3d5", created_at=now - timedelta(days=49),
        ),
        Document(
            customer_id=3, doc_type="id_proof",
            file_path="/docs/maria_id.pdf",
            extracted_json=json.dumps({"name": "Maria Elena Garcia", "dob": "1992-11-05", "id_number": "ID-G9876543"}),
            confidence_json=json.dumps({"name": 0.96, "dob": 0.94, "id_number": 0.97}),
            checksum="sha256:e5f6a1b2c3d6", created_at=now - timedelta(days=49),
        ),
        Document(
            customer_id=4, doc_type="id_proof",
            file_path="/docs/james_id.pdf",
            extracted_json=json.dumps({"name": "James Alan Williams", "dob": "1978-04-20", "id_number": "ID-W55667788"}),
            confidence_json=json.dumps({"name": 0.95, "dob": 0.92, "id_number": 0.96}),
            checksum="sha256:f6a1b2c3d4e5", created_at=now - timedelta(days=44),
        ),
        Document(
            customer_id=5, doc_type="business_registration",
            file_path="/docs/patricia_biz_reg.pdf",
            extracted_json=json.dumps({"legal_name": "Davis Financial Advisors", "reg_id": "REG-2026-D34567", "address": "789 Maple Dr, Denver, CO 80201", "incorporation_date": "2018-09-15"}),
            confidence_json=json.dumps({"legal_name": 0.97, "reg_id": 0.99, "address": 0.95, "incorporation_date": 0.93}),
            checksum="sha256:a2b3c4d5e6f7", created_at=now - timedelta(days=39),
        ),
        Document(
            customer_id=5, doc_type="ownership",
            file_path="/docs/patricia_ownership.pdf",
            extracted_json=json.dumps({"owners": [{"name": "Patricia Davis", "ownership_pct": 100.0, "type": "person"}]}),
            confidence_json=json.dumps({"owners": 0.97}),
            checksum="sha256:a2b3c4d5e6f8", created_at=now - timedelta(days=39),
        ),
        Document(
            customer_id=5, doc_type="id_proof",
            file_path="/docs/patricia_id.pdf",
            extracted_json=json.dumps({"name": "Patricia Ann Davis", "dob": "1988-06-30", "id_number": "ID-D3456789"}),
            confidence_json=json.dumps({"name": 0.97, "dob": 0.95, "id_number": 0.98}),
            checksum="sha256:a2b3c4d5e6f9", created_at=now - timedelta(days=39),
        ),
        Document(
            customer_id=6, doc_type="id_proof",
            file_path="/docs/michael_id.pdf",
            extracted_json=json.dumps({"name": "Michael Ray Thompson", "dob": "1975-09-12", "id_number": "ID-T44556677"}),
            confidence_json=json.dumps({"name": 0.90, "dob": 0.88, "id_number": 0.92}),
            checksum="sha256:b3c4d5e6f7a2", created_at=now - timedelta(days=34),
        ),
        Document(
            customer_id=7, doc_type="business_registration",
            file_path="/docs/jennifer_biz_reg.pdf",
            extracted_json=json.dumps({"legal_name": "Martinez Creative Agency", "reg_id": "REG-2026-M78901", "address": "321 Elm St, Miami, FL 33101", "incorporation_date": "2022-01-20"}),
            confidence_json=json.dumps({"legal_name": 0.98, "reg_id": 0.99, "address": 0.97, "incorporation_date": 0.96}),
            checksum="sha256:c4d5e6f7a2b3", created_at=now - timedelta(days=29),
        ),
        Document(
            customer_id=7, doc_type="ownership",
            file_path="/docs/jennifer_ownership.pdf",
            extracted_json=json.dumps({"owners": [{"name": "Jennifer Martinez", "ownership_pct": 100.0, "type": "person"}]}),
            confidence_json=json.dumps({"owners": 0.98}),
            checksum="sha256:c4d5e6f7a2b4", created_at=now - timedelta(days=29),
        ),
        Document(
            customer_id=7, doc_type="id_proof",
            file_path="/docs/jennifer_id.pdf",
            extracted_json=json.dumps({"name": "Jennifer Rose Martinez", "dob": "1995-01-25", "id_number": "ID-M7890123"}),
            confidence_json=json.dumps({"name": 0.98, "dob": 0.97, "id_number": 0.99}),
            checksum="sha256:c4d5e6f7a2b5", created_at=now - timedelta(days=29),
        ),
        Document(
            customer_id=8, doc_type="id_proof",
            file_path="/docs/david_id.pdf",
            extracted_json=json.dumps({"name": "David James Wilson", "dob": "1980-12-08", "id_number": "ID-W99887766"}),
            confidence_json=json.dumps({"name": 0.91, "dob": 0.89, "id_number": 0.93}),
            checksum="sha256:d5e6f7a2b3c4", created_at=now - timedelta(days=24),
        ),
        Document(
            customer_id=9, doc_type="business_registration",
            file_path="/docs/sarah_biz_reg.pdf",
            extracted_json=json.dumps({"legal_name": "Anderson Analytics LLC", "reg_id": "REG-2026-A23456", "address": "555 Pine Rd, Seattle, WA 98101", "incorporation_date": "2021-08-05"}),
            confidence_json=json.dumps({"legal_name": 0.97, "reg_id": 0.99, "address": 0.96, "incorporation_date": 0.95}),
            checksum="sha256:e6f7a2b3c4d5", created_at=now - timedelta(days=19),
        ),
        Document(
            customer_id=9, doc_type="ownership",
            file_path="/docs/sarah_ownership.pdf",
            extracted_json=json.dumps({"owners": [{"name": "Sarah Anderson", "ownership_pct": 100.0, "type": "person"}]}),
            confidence_json=json.dumps({"owners": 0.97}),
            checksum="sha256:e6f7a2b3c4d6", created_at=now - timedelta(days=19),
        ),
        Document(
            customer_id=9, doc_type="id_proof",
            file_path="/docs/sarah_id.pdf",
            extracted_json=json.dumps({"name": "Sarah Lynn Anderson", "dob": "1993-08-18", "id_number": "ID-A2345678"}),
            confidence_json=json.dumps({"name": 0.97, "dob": 0.96, "id_number": 0.98}),
            checksum="sha256:e6f7a2b3c4d7", created_at=now - timedelta(days=19),
        ),
        Document(
            customer_id=11, doc_type="business_registration",
            file_path="/docs/karen_biz_reg.pdf",
            extracted_json=json.dumps({"legal_name": "Brown Consulting Group", "reg_id": "REG-2026-B65432", "address": "100 Main St, Boston, MA 02101", "incorporation_date": "2019-11-20"}),
            confidence_json=json.dumps({"legal_name": 0.98, "reg_id": 0.99, "address": 0.96, "incorporation_date": 0.97}),
            checksum="sha256:f7a2b3c4d5e6", created_at=now - timedelta(days=11),
        ),
        Document(
            customer_id=11, doc_type="ownership",
            file_path="/docs/karen_ownership.pdf",
            extracted_json=json.dumps({"owners": [{"name": "Karen Brown", "ownership_pct": 100.0, "type": "person"}]}),
            confidence_json=json.dumps({"owners": 0.98}),
            checksum="sha256:f7a2b3c4d5e7", created_at=now - timedelta(days=11),
        ),
        Document(
            customer_id=11, doc_type="id_proof",
            file_path="/docs/karen_id.pdf",
            extracted_json=json.dumps({"name": "Karen Sue Brown", "dob": "1987-02-14", "id_number": "ID-B6543210"}),
            confidence_json=json.dumps({"name": 0.98, "dob": 0.96, "id_number": 0.99}),
            checksum="sha256:f7a2b3c4d5e8", created_at=now - timedelta(days=11),
        ),
        Document(
            customer_id=12, doc_type="business_registration",
            file_path="/docs/daniel_biz_reg.pdf",
            extracted_json=json.dumps({"legal_name": "Lee Tech Solutions", "reg_id": "REG-2026-L33445", "address": "200 Tech Park, Austin, TX 73301", "incorporation_date": "2022-05-01"}),
            confidence_json=json.dumps({"legal_name": 0.96, "reg_id": 0.99, "address": 0.94, "incorporation_date": 0.95}),
            checksum="sha256:a3b4c5d6e7f8", created_at=now - timedelta(days=7),
        ),
        Document(
            customer_id=12, doc_type="ownership",
            file_path="/docs/daniel_ownership.pdf",
            extracted_json=json.dumps({"owners": [{"name": "Daniel Lee", "ownership_pct": 80.0, "type": "person"}, {"name": "Hyun Lee", "ownership_pct": 20.0, "type": "person"}]}),
            confidence_json=json.dumps({"owners": 0.94}),
            checksum="sha256:a3b4c5d6e7f9", created_at=now - timedelta(days=7),
        ),
        Document(
            customer_id=12, doc_type="id_proof",
            file_path="/docs/daniel_id.pdf",
            extracted_json=json.dumps({"name": "Daniel Hyun Lee", "dob": "1991-05-09", "id_number": "ID-L33445566"}),
            confidence_json=json.dumps({"name": 0.96, "dob": 0.94, "id_number": 0.97}),
            checksum="sha256:a3b4c5d6e7g0", created_at=now - timedelta(days=7),
        ),
    ]
    db.add_all(documents)
    db.flush()

    ubo_relations = [
        UBORelation(customer_id=4, owner_name="Williams Capital Group LLC", owner_type="company", ownership_pct=80.0),
        UBORelation(customer_id=4, owner_name="Sandra Williams", owner_type="person", ownership_pct=20.0),
        UBORelation(customer_id=6, owner_name="Thompson Holdings Inc", owner_type="company", ownership_pct=51.0),
        UBORelation(customer_id=6, owner_name="Rachel Thompson", owner_type="person", ownership_pct=30.0),
        UBORelation(customer_id=6, owner_name="Omega Ventures LP", owner_type="company", ownership_pct=19.0),
        UBORelation(customer_id=8, owner_name="Wilson Trading Corp", owner_type="company", ownership_pct=100.0),
        UBORelation(customer_id=10, owner_name="Taylor Enterprises LLC", owner_type="company", ownership_pct=60.0),
        UBORelation(customer_id=10, owner_name="Christopher Taylor", owner_type="person", ownership_pct=40.0),
        UBORelation(customer_id=12, owner_name="Lee & Associates LLC", owner_type="company", ownership_pct=50.0),
        UBORelation(customer_id=12, owner_name="Daniel Lee", owner_type="person", ownership_pct=50.0),
    ]
    db.add_all(ubo_relations)
    db.flush()

    transactions = [
        # Alice Johnson (ID 1) - normal retail banking
        Transaction(customer_id=1, counterparty="Amazon.com", direction="OUT", amount=189.99, currency="USD", timestamp=now - timedelta(days=28)),
        Transaction(customer_id=1, counterparty="Whole Foods Market", direction="OUT", amount=142.50, currency="USD", timestamp=now - timedelta(days=25)),
        Transaction(customer_id=1, counterparty="Springfield Corp (Payroll)", direction="IN", amount=4800.00, currency="USD", timestamp=now - timedelta(days=15)),
        Transaction(customer_id=1, counterparty="State Farm Insurance", direction="OUT", amount=225.00, currency="USD", timestamp=now - timedelta(days=10)),
        Transaction(customer_id=1, counterparty="Springfield Corp (Payroll)", direction="IN", amount=4800.00, currency="USD", timestamp=now - timedelta(days=1)),

        # Robert Chen (ID 2) - tech professional, normal
        Transaction(customer_id=2, counterparty="Google LLC (Payroll)", direction="IN", amount=12500.00, currency="USD", timestamp=now - timedelta(days=30)),
        Transaction(customer_id=2, counterparty="Chase Mortgage", direction="OUT", amount=3200.00, currency="USD", timestamp=now - timedelta(days=28)),
        Transaction(customer_id=2, counterparty="Fidelity Investments", direction="OUT", amount=5000.00, currency="USD", timestamp=now - timedelta(days=20)),
        Transaction(customer_id=2, counterparty="Google LLC (Payroll)", direction="IN", amount=12500.00, currency="USD", timestamp=now - timedelta(days=15)),
        Transaction(customer_id=2, counterparty="Tesla Inc", direction="OUT", amount=899.00, currency="USD", timestamp=now - timedelta(days=5)),

        # Maria Garcia (ID 3) - small business owner, moderate volume
        Transaction(customer_id=3, counterparty="Sysco Food Services", direction="OUT", amount=4500.00, currency="USD", timestamp=now - timedelta(days=30)),
        Transaction(customer_id=3, counterparty="POS Terminal Deposits", direction="IN", amount=8200.00, currency="USD", timestamp=now - timedelta(days=28)),
        Transaction(customer_id=3, counterparty="TX Workforce Commission", direction="OUT", amount=1800.00, currency="USD", timestamp=now - timedelta(days=25)),
        Transaction(customer_id=3, counterparty="POS Terminal Deposits", direction="IN", amount=9100.00, currency="USD", timestamp=now - timedelta(days=21)),
        Transaction(customer_id=3, counterparty="US Foods", direction="OUT", amount=3800.00, currency="USD", timestamp=now - timedelta(days=18)),
        Transaction(customer_id=3, counterparty="POS Terminal Deposits", direction="IN", amount=7600.00, currency="USD", timestamp=now - timedelta(days=14)),

        # James Williams (ID 4) - STRUCTURING pattern (cash deposits just below $10k)
        Transaction(customer_id=4, counterparty="Cash Deposit, Branch ATM", direction="IN", amount=9500.00, currency="USD", timestamp=now - timedelta(days=10, hours=14)),
        Transaction(customer_id=4, counterparty="Cash Deposit, Branch ATM", direction="IN", amount=9200.00, currency="USD", timestamp=now - timedelta(days=10, hours=6)),
        Transaction(customer_id=4, counterparty="Cash Deposit, Branch ATM", direction="IN", amount=9700.00, currency="USD", timestamp=now - timedelta(days=9, hours=18)),
        Transaction(customer_id=4, counterparty="Cash Deposit, Branch ATM", direction="IN", amount=9400.00, currency="USD", timestamp=now - timedelta(days=9, hours=4)),
        Transaction(customer_id=4, counterparty="Wire to offshore, Cayman NatBank", direction="OUT", amount=35000.00, currency="USD", timestamp=now - timedelta(days=8)),

        # Patricia Davis (ID 5) - normal activity
        Transaction(customer_id=5, counterparty="Lockheed Martin (Payroll)", direction="IN", amount=7200.00, currency="USD", timestamp=now - timedelta(days=30)),
        Transaction(customer_id=5, counterparty="Wells Fargo Mortgage", direction="OUT", amount=2100.00, currency="USD", timestamp=now - timedelta(days=28)),
        Transaction(customer_id=5, counterparty="Costco Wholesale", direction="OUT", amount=456.78, currency="USD", timestamp=now - timedelta(days=20)),
        Transaction(customer_id=5, counterparty="Lockheed Martin (Payroll)", direction="IN", amount=7200.00, currency="USD", timestamp=now - timedelta(days=15)),

        # Michael Thompson (ID 6) - RAPID IN-OUT + High-value wire
        Transaction(customer_id=6, counterparty="Wire from Cayman Islands Ltd", direction="IN", amount=150000.00, currency="USD", timestamp=now - timedelta(days=6, hours=10)),
        Transaction(customer_id=6, counterparty="Wire to Panama Holdings SA", direction="OUT", amount=145000.00, currency="USD", timestamp=now - timedelta(days=6, hours=2)),
        Transaction(customer_id=6, counterparty="Wire from Dubai FZ Corp", direction="IN", amount=85000.00, currency="USD", timestamp=now - timedelta(days=3, hours=8)),
        Transaction(customer_id=6, counterparty="Wire to Hong Kong Trade Co", direction="OUT", amount=82000.00, currency="USD", timestamp=now - timedelta(days=3, hours=1)),

        # Jennifer Martinez (ID 7) - normal activity
        Transaction(customer_id=7, counterparty="Baptist Health (Payroll)", direction="IN", amount=5500.00, currency="USD", timestamp=now - timedelta(days=20)),
        Transaction(customer_id=7, counterparty="Publix Supermarket", direction="OUT", amount=210.30, currency="USD", timestamp=now - timedelta(days=18)),
        Transaction(customer_id=7, counterparty="Venmo, Rent Split", direction="OUT", amount=1200.00, currency="USD", timestamp=now - timedelta(days=15)),

        # David Wilson (ID 8) - STRUCTURING + OFAC match + SAR candidate
        Transaction(customer_id=8, counterparty="Cash Deposit, Teller", direction="IN", amount=9900.00, currency="USD", timestamp=now - timedelta(days=14, hours=16)),
        Transaction(customer_id=8, counterparty="Cash Deposit, Teller", direction="IN", amount=9850.00, currency="USD", timestamp=now - timedelta(days=14, hours=8)),
        Transaction(customer_id=8, counterparty="Cash Deposit, Teller", direction="IN", amount=9950.00, currency="USD", timestamp=now - timedelta(days=13, hours=12)),
        Transaction(customer_id=8, counterparty="Wire to BVI Corp Account", direction="OUT", amount=28000.00, currency="USD", timestamp=now - timedelta(days=12)),
        Transaction(customer_id=8, counterparty="Cash Deposit, ATM", direction="IN", amount=9800.00, currency="USD", timestamp=now - timedelta(days=5, hours=20)),
        Transaction(customer_id=8, counterparty="Cash Deposit, ATM", direction="IN", amount=9750.00, currency="USD", timestamp=now - timedelta(days=5, hours=10)),
        Transaction(customer_id=8, counterparty="Cashier Check, payable to bearer", direction="OUT", amount=18500.00, currency="USD", timestamp=now - timedelta(days=4)),

        # Sarah Anderson (ID 9) - normal activity
        Transaction(customer_id=9, counterparty="Microsoft Corp (Payroll)", direction="IN", amount=9800.00, currency="USD", timestamp=now - timedelta(days=15)),
        Transaction(customer_id=9, counterparty="Nordstrom", direction="OUT", amount=345.60, currency="USD", timestamp=now - timedelta(days=12)),
        Transaction(customer_id=9, counterparty="Vanguard 401k", direction="OUT", amount=2500.00, currency="USD", timestamp=now - timedelta(days=10)),

        # Christopher Taylor (ID 10) - dormant reactivation pattern
        Transaction(customer_id=10, counterparty="ACH, Unknown Originator", direction="IN", amount=25000.00, currency="USD", timestamp=now - timedelta(days=3)),
        Transaction(customer_id=10, counterparty="Zelle, Multiple Recipients", direction="OUT", amount=4900.00, currency="USD", timestamp=now - timedelta(days=2, hours=20)),
        Transaction(customer_id=10, counterparty="Zelle, Multiple Recipients", direction="OUT", amount=4800.00, currency="USD", timestamp=now - timedelta(days=2, hours=16)),
        Transaction(customer_id=10, counterparty="Zelle, Multiple Recipients", direction="OUT", amount=4700.00, currency="USD", timestamp=now - timedelta(days=2, hours=12)),

        # Karen Brown (ID 11) - normal activity
        Transaction(customer_id=11, counterparty="Beth Israel Hospital (Payroll)", direction="IN", amount=6800.00, currency="USD", timestamp=now - timedelta(days=10)),
        Transaction(customer_id=11, counterparty="Trader Joe's", direction="OUT", amount=125.40, currency="USD", timestamp=now - timedelta(days=8)),

        # Daniel Lee (ID 12) - moderate risk, international wires
        Transaction(customer_id=12, counterparty="Wire from Seoul, Lee Family Trust", direction="IN", amount=50000.00, currency="USD", timestamp=now - timedelta(days=5)),
        Transaction(customer_id=12, counterparty="TD Ameritrade", direction="OUT", amount=25000.00, currency="USD", timestamp=now - timedelta(days=4)),
        Transaction(customer_id=12, counterparty="Wire to Tokyo, Nomura Securities", direction="OUT", amount=20000.00, currency="USD", timestamp=now - timedelta(days=3)),
    ]
    db.add_all(transactions)
    db.flush()

    alerts = [
        Alert(
            customer_id=4, transaction_id=17,
            typology="STRUCTURING", severity="high", rule_id=1, status="OPEN",
            evidence_json=json.dumps({
                "rule": "structuring", "version": "1",
                "transactions": [17, 18, 19, 20],
                "amounts": [9500, 9200, 9700, 9400],
                "threshold": 10000, "window_hours": 48,
                "pattern": "4 cash deposits below $10,000 CTR threshold in 32h, potential BSA structuring violation",
            }),
            created_at=now - timedelta(days=9),
        ),
        Alert(
            customer_id=6, transaction_id=26,
            typology="RAPID_IN_OUT", severity="critical", rule_id=2, status="OPEN",
            evidence_json=json.dumps({
                "rule": "rapid-in-out", "version": "1",
                "inflow_tx": 26, "outflow_tx": 27,
                "inflow_amount": 150000, "outflow_amount": 145000,
                "gap_hours": 8, "outflow_ratio": 0.967,
                "pattern": "$150K wire from Cayman Islands followed by $145K wire to Panama within 8 hours, layering indicator",
            }),
            created_at=now - timedelta(days=5),
        ),
        Alert(
            customer_id=6, transaction_id=28,
            typology="RAPID_IN_OUT", severity="high", rule_id=2, status="OPEN",
            evidence_json=json.dumps({
                "rule": "rapid-in-out", "version": "1",
                "inflow_tx": 28, "outflow_tx": 29,
                "inflow_amount": 85000, "outflow_amount": 82000,
                "gap_hours": 7, "outflow_ratio": 0.965,
                "pattern": "$85K wire from Dubai followed by $82K wire to Hong Kong within 7 hours, second layering instance",
            }),
            created_at=now - timedelta(days=2),
        ),
        Alert(
            customer_id=8, transaction_id=33,
            typology="STRUCTURING", severity="high", rule_id=1, status="OPEN",
            evidence_json=json.dumps({
                "rule": "structuring", "version": "1",
                "transactions": [33, 34, 35],
                "amounts": [9900, 9850, 9950],
                "threshold": 10000, "window_hours": 48,
                "pattern": "3 cash deposits at $9,850-$9,950 range via teller in 24h, classic structuring pattern",
            }),
            created_at=now - timedelta(days=13),
        ),
        Alert(
            customer_id=8, transaction_id=37,
            typology="STRUCTURING", severity="high", rule_id=1, status="OPEN",
            evidence_json=json.dumps({
                "rule": "structuring", "version": "1",
                "transactions": [37, 38],
                "amounts": [9800, 9750],
                "threshold": 10000, "window_hours": 48,
                "pattern": "2nd structuring episode in 10 days, repeat pattern, SAR candidate",
                "prior_alerts": [4],
            }),
            created_at=now - timedelta(days=4),
        ),
        Alert(
            customer_id=10, transaction_id=43,
            typology="STRUCTURING", severity="medium", rule_id=1, status="OPEN",
            evidence_json=json.dumps({
                "rule": "structuring", "version": "1",
                "transactions": [44, 45, 46],
                "amounts": [4900, 4800, 4700],
                "threshold": 5000, "window_hours": 8,
                "pattern": "Zelle transfers split just below $5K each within 8 hours after $25K ACH deposit, possible money mule",
            }),
            created_at=now - timedelta(days=2),
        ),
    ]
    db.add_all(alerts)
    db.flush()

    cases = [
        Case(
            customer_id=6, status="OPEN", priority="HIGH",
            created_at=now - timedelta(days=5),
        ),
        Case(
            customer_id=8, status="OPEN", priority="HIGH",
            created_at=now - timedelta(days=13),
        ),
        Case(
            customer_id=4, status="OPEN", priority="MED",
            created_at=now - timedelta(days=9),
        ),
    ]
    db.add_all(cases)
    db.flush()

    case_events = [
        CaseEvent(case_id=1, event_type="CASE_OPENED",
                  payload_json=json.dumps({"reason": "Rapid in-out pattern detected, $150K Cayman to $145K Panama within 8h", "alert_ids": [2, 3], "customer": "Michael Thompson"}),
                  created_at=now - timedelta(days=5)),
        CaseEvent(case_id=1, event_type="ALERT_LINKED",
                  payload_json=json.dumps({"alert_id": 2, "typology": "RAPID_IN_OUT", "severity": "critical"}),
                  created_at=now - timedelta(days=5)),
        CaseEvent(case_id=1, event_type="ALERT_LINKED",
                  payload_json=json.dumps({"alert_id": 3, "typology": "RAPID_IN_OUT", "severity": "high"}),
                  created_at=now - timedelta(days=2)),
        CaseEvent(case_id=2, event_type="CASE_OPENED",
                  payload_json=json.dumps({"reason": "Repeat structuring pattern, 2 episodes in 10 days + OFAC SDN match", "alert_ids": [4, 5], "customer": "David Wilson"}),
                  created_at=now - timedelta(days=13)),
        CaseEvent(case_id=2, event_type="ALERT_LINKED",
                  payload_json=json.dumps({"alert_id": 4, "typology": "STRUCTURING", "severity": "high"}),
                  created_at=now - timedelta(days=13)),
        CaseEvent(case_id=2, event_type="ALERT_LINKED",
                  payload_json=json.dumps({"alert_id": 5, "typology": "STRUCTURING", "severity": "high"}),
                  created_at=now - timedelta(days=4)),
        CaseEvent(case_id=2, event_type="ESCALATED",
                  payload_json=json.dumps({"reason": "OFAC SDN match confirmed, David Wilson, program SDNTK. Escalating to BSA Officer for SAR filing determination.", "escalated_by": "system"}),
                  created_at=now - timedelta(days=12)),
        CaseEvent(case_id=3, event_type="CASE_OPENED",
                  payload_json=json.dumps({"reason": "Structuring detected, 4 cash deposits below $10K CTR threshold", "alert_ids": [1], "customer": "James Williams"}),
                  created_at=now - timedelta(days=9)),
        CaseEvent(case_id=3, event_type="ALERT_LINKED",
                  payload_json=json.dumps({"alert_id": 1, "typology": "STRUCTURING", "severity": "high"}),
                  created_at=now - timedelta(days=9)),
    ]
    db.add_all(case_events)
    db.flush()

    reg_sources = [
        RegSource(
            name="FinCEN, Bank Secrecy Act (BSA)",
            url="https://www.fincen.gov/resources/statutes-and-regulations/bank-secrecy-act",
            last_hash=None, last_checked_at=None,
        ),
        RegSource(
            name="FinCEN, CDD Final Rule (31 CFR 1010.230)",
            url="https://www.fincen.gov/resources/statutes-and-regulations/cdd-final-rule",
            last_hash=None, last_checked_at=None,
        ),
        RegSource(
            name="OFAC, SDN List Updates",
            url="https://sanctionssearch.ofac.treas.gov/",
            last_hash=None, last_checked_at=None,
        ),
        RegSource(
            name="FFIEC, BSA/AML Examination Manual",
            url="https://bsaaml.ffiec.gov/manual",
            last_hash=None, last_checked_at=None,
        ),
        RegSource(
            name="FinCEN, Corporate Transparency Act (CTA) BOI",
            url="https://www.fincen.gov/boi",
            last_hash=None, last_checked_at=None,
        ),
        RegSource(
            name="SEC, Regulation S-P (Customer Privacy)",
            url="https://www.sec.gov/rules/final/2024/34-99922.htm",
            last_hash=None, last_checked_at=None,
        ),
        RegSource(
            name="CFPB, Fair Lending & ECOA Updates",
            url="https://www.consumerfinance.gov/compliance/supervisory-highlights/",
            last_hash=None, last_checked_at=None,
        ),
        RegSource(
            name="FATF, Mutual Evaluation of United States",
            url="https://www.fatf-gafi.org/en/countries/detail/United-States.html",
            last_hash=None, last_checked_at=None,
        ),
        RegSource(
            name="OCC, Enforcement Actions & Bulletins",
            url="https://www.occ.treas.gov/topics/laws-and-regulations/enforcement-actions/index-enforcement-actions.html",
            last_hash=None, last_checked_at=None,
        ),
        RegSource(
            name="FinCEN, SAR Filing Guidance (FIN-2024-A001)",
            url="https://www.fincen.gov/resources/advisories",
            last_hash=None, last_checked_at=None,
        ),
        RegSource(
            name="Dodd-Frank Act, Title X (Consumer Protection)",
            url="https://www.congress.gov/bill/111th-congress/house-bill/4173",
            last_hash=None, last_checked_at=None,
        ),
        RegSource(
            name="USA PATRIOT Act, Section 311-314",
            url="https://www.fincen.gov/resources/statutes-and-regulations/usa-patriot-act",
            last_hash=None, last_checked_at=None,
        ),
    ]
    db.add_all(reg_sources)
    db.flush()

    audit_entries = [
        AuditLog(actor="system", action="CUSTOMER_CREATED", object_type="customer", object_id=1, metadata_json=json.dumps({"name": "Alice Johnson", "country": "US"}), created_at=now - timedelta(days=60)),
        AuditLog(actor="system", action="KYC_VERIFIED", object_type="customer", object_id=1, metadata_json=json.dumps({"risk_score": 20, "method": "automated_stp"}), created_at=now - timedelta(days=58)),
        AuditLog(actor="system", action="CUSTOMER_CREATED", object_type="customer", object_id=2, metadata_json=json.dumps({"name": "Robert Chen", "country": "US"}), created_at=now - timedelta(days=55)),
        AuditLog(actor="system", action="KYC_VERIFIED", object_type="customer", object_id=2, metadata_json=json.dumps({"risk_score": 30, "method": "automated_stp"}), created_at=now - timedelta(days=53)),
        AuditLog(actor="system", action="CUSTOMER_CREATED", object_type="customer", object_id=3, metadata_json=json.dumps({"name": "Maria Garcia", "country": "US"}), created_at=now - timedelta(days=50)),
        AuditLog(actor="system", action="KYC_VERIFIED", object_type="customer", object_id=3, metadata_json=json.dumps({"risk_score": 20, "method": "automated_stp"}), created_at=now - timedelta(days=48)),
        AuditLog(actor="system", action="CUSTOMER_CREATED", object_type="customer", object_id=4, metadata_json=json.dumps({"name": "James Williams", "country": "US"}), created_at=now - timedelta(days=45)),
        AuditLog(actor="system", action="KYC_FLAGGED", object_type="customer", object_id=4, metadata_json=json.dumps({"reason": "Missing documents + open AML alert", "risk_score": 65}), created_at=now - timedelta(days=43)),
        AuditLog(actor="system", action="CUSTOMER_CREATED", object_type="customer", object_id=5, metadata_json=json.dumps({"name": "Patricia Davis", "country": "US"}), created_at=now - timedelta(days=40)),
        AuditLog(actor="system", action="KYC_VERIFIED", object_type="customer", object_id=5, metadata_json=json.dumps({"risk_score": 20, "method": "automated_stp"}), created_at=now - timedelta(days=38)),
        AuditLog(actor="system", action="CUSTOMER_CREATED", object_type="customer", object_id=6, metadata_json=json.dumps({"name": "Michael Thompson", "country": "US"}), created_at=now - timedelta(days=35)),
        AuditLog(actor="system", action="KYC_FLAGGED", object_type="customer", object_id=6, metadata_json=json.dumps({"reason": "Missing documents + complex ownership + open AML alerts", "risk_score": 80}), created_at=now - timedelta(days=33)),
        AuditLog(actor="system", action="CUSTOMER_CREATED", object_type="customer", object_id=7, metadata_json=json.dumps({"name": "Jennifer Martinez", "country": "US"}), created_at=now - timedelta(days=30)),
        AuditLog(actor="system", action="KYC_VERIFIED", object_type="customer", object_id=7, metadata_json=json.dumps({"risk_score": 20, "method": "automated_stp"}), created_at=now - timedelta(days=28)),
        AuditLog(actor="system", action="CUSTOMER_CREATED", object_type="customer", object_id=8, metadata_json=json.dumps({"name": "David Wilson", "country": "US"}), created_at=now - timedelta(days=25)),
        AuditLog(actor="system", action="KYC_FLAGGED", object_type="customer", object_id=8, metadata_json=json.dumps({"reason": "Missing documents + open AML alerts + complex ownership", "risk_score": 75}), created_at=now - timedelta(days=23)),
        AuditLog(actor="system", action="ALERT_CREATED", object_type="alert", object_id=1, metadata_json=json.dumps({"typology": "STRUCTURING", "customer": "James Williams", "severity": "high"}), created_at=now - timedelta(days=9)),
        AuditLog(actor="system", action="ALERT_CREATED", object_type="alert", object_id=2, metadata_json=json.dumps({"typology": "RAPID_IN_OUT", "customer": "Michael Thompson", "severity": "critical"}), created_at=now - timedelta(days=5)),
        AuditLog(actor="system", action="ALERT_CREATED", object_type="alert", object_id=3, metadata_json=json.dumps({"typology": "RAPID_IN_OUT", "customer": "Michael Thompson", "severity": "high"}), created_at=now - timedelta(days=2)),
        AuditLog(actor="system", action="ALERT_CREATED", object_type="alert", object_id=4, metadata_json=json.dumps({"typology": "STRUCTURING", "customer": "David Wilson", "severity": "high"}), created_at=now - timedelta(days=13)),
        AuditLog(actor="system", action="ALERT_CREATED", object_type="alert", object_id=5, metadata_json=json.dumps({"typology": "STRUCTURING", "customer": "David Wilson", "severity": "high"}), created_at=now - timedelta(days=4)),
        AuditLog(actor="system", action="ALERT_CREATED", object_type="alert", object_id=6, metadata_json=json.dumps({"typology": "STRUCTURING", "customer": "Christopher Taylor", "severity": "medium"}), created_at=now - timedelta(days=2)),
        AuditLog(actor="system", action="CASE_OPENED", object_type="case", object_id=1, metadata_json=json.dumps({"customer": "Michael Thompson", "priority": "HIGH", "reason": "Rapid in-out layering pattern"}), created_at=now - timedelta(days=5)),
        AuditLog(actor="system", action="CASE_OPENED", object_type="case", object_id=2, metadata_json=json.dumps({"customer": "David Wilson", "priority": "HIGH", "reason": "Repeat structuring + OFAC SDN match"}), created_at=now - timedelta(days=13)),
        AuditLog(actor="system", action="CASE_ESCALATED", object_type="case", object_id=2, metadata_json=json.dumps({"reason": "OFAC SDN match confirmed, escalated to BSA Officer"}), created_at=now - timedelta(days=12)),
        AuditLog(actor="system", action="CASE_OPENED", object_type="case", object_id=3, metadata_json=json.dumps({"customer": "James Williams", "priority": "MED", "reason": "Structuring pattern detected"}), created_at=now - timedelta(days=9)),
        AuditLog(actor="system", action="CUSTOMER_CREATED", object_type="customer", object_id=9, metadata_json=json.dumps({"name": "Sarah Anderson", "country": "US"}), created_at=now - timedelta(days=20)),
        AuditLog(actor="system", action="KYC_VERIFIED", object_type="customer", object_id=9, metadata_json=json.dumps({"risk_score": 20, "method": "automated_stp"}), created_at=now - timedelta(days=18)),
        AuditLog(actor="system", action="CUSTOMER_CREATED", object_type="customer", object_id=10, metadata_json=json.dumps({"name": "Christopher Taylor", "country": "US"}), created_at=now - timedelta(days=15)),
        AuditLog(actor="system", action="CUSTOMER_CREATED", object_type="customer", object_id=11, metadata_json=json.dumps({"name": "Karen Brown", "country": "US"}), created_at=now - timedelta(days=12)),
        AuditLog(actor="system", action="KYC_VERIFIED", object_type="customer", object_id=11, metadata_json=json.dumps({"risk_score": 20, "method": "automated_stp"}), created_at=now - timedelta(days=10)),
        AuditLog(actor="system", action="CUSTOMER_CREATED", object_type="customer", object_id=12, metadata_json=json.dumps({"name": "Daniel Lee", "country": "US"}), created_at=now - timedelta(days=8)),
        AuditLog(actor="system", action="KYC_VERIFIED", object_type="customer", object_id=12, metadata_json=json.dumps({"risk_score": 25, "method": "automated_stp"}), created_at=now - timedelta(days=6)),
    ]
    db.add_all(audit_entries)

    notifications = [
        Notification(
            sender="FinCEN Regulatory Affairs",
            subject="Updated CDD Rule: Beneficial Ownership Threshold Change",
            body="FinCEN has proposed lowering the beneficial ownership reporting threshold from 25% to 10% for legal entity customers. This change affects CDD/EDD procedures and may require updates to KYC risk scoring models. Effective date: Q3 2026. Please review and determine if internal rule adjustments are needed.",
            category="REGULATORY",
            priority="HIGH",
            created_at=now - timedelta(hours=2),
        ),
        Notification(
            sender="BSA Compliance Team",
            subject="SAR Filing Deadline Reminder: Case #2 (David Wilson)",
            body="Case #2 involving David Wilson has been escalated for 12 days. Per BSA regulations, a Suspicious Activity Report must be filed within 30 days of initial detection. Current evidence includes OFAC SDN match (program SDNTK) and repeat structuring deposits ($9,850-$9,950). Please review case evidence and approve SAR submission.",
            category="AML",
            priority="HIGH",
            created_at=now - timedelta(hours=6),
        ),
        Notification(
            sender="OFAC Sanctions Division",
            subject="SDN List Update: 47 New Entries Added",
            body="The OFAC Specially Designated Nationals list has been updated with 47 new entries. Categories affected: SDNTK (12 entries), SDGT (8 entries), and others. All customer screening should be re-run against the updated list. Attached is the delta file for review.",
            category="SANCTIONS",
            priority="HIGH",
            created_at=now - timedelta(days=1),
        ),
        Notification(
            sender="Internal Audit Department",
            subject="Q1 2026 Compliance Audit: Documentation Request",
            body="The Q1 2026 compliance audit is scheduled for next month. Please ensure all case files have complete audit trails, evidence packets are exportable, and rule change histories are documented. The audit team will review KYC verification rates, AML alert resolution times, and regulatory change response metrics.",
            category="GOVERNANCE",
            priority="NORMAL",
            created_at=now - timedelta(days=2),
        ),
        Notification(
            sender="Risk Management",
            subject="High-Risk Customer Alert: Unusual Transaction Pattern",
            body="Automated monitoring has detected an unusual transaction pattern for customer Michael Thompson (ID: 5). Three wire transfers totaling $445,000 were routed through correspondent banks in high-risk jurisdictions within a 48-hour window. This exceeds the rapid-in-out threshold. Recommend immediate review.",
            category="AML",
            priority="URGENT",
            created_at=now - timedelta(hours=1),
        ),
    ]
    db.add_all(notifications)

    db.commit()
    db.close()
    print("Database seeded successfully with USA-focused demo data.")


if __name__ == "__main__":
    seed_database()
