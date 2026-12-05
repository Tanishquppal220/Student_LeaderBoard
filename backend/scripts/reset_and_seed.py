#!/usr/bin/env python3
"""
Database Reset & Realistic Placeholder Seeding Script
=====================================================
1. Cleans all dirty test artifacts from student_leaderboard (PostgreSQL).
2. Flushes Redis DB 0 (removes outdated sorted sets and leaderboard cache).
3. Ensures institutional scoring weights are initialized with standard weights.
4. Seeds clean demo accounts:
   - Admin: admin@university.edu / AdminSecretPassword123!
   - Demo Student: demo_student@university.edu / SecurePassword123!
5. Seeds 14 diverse, realistic students across departments (CSE, AI/DS, ECE, IT, MECH)
   and graduation batches (2025, 2026, 2027, 2028) with:
   - Authentic names, GPA distribution, avatar references
   - Rich projects, certifications, hackathons, publications, and internships
   - Real AI scorecards with transparent justifications, confidence scores & tips
   - 2-3 live edge-case triage items (FLAGGED_FOR_REVIEW, NEEDS_CLARIFICATION) with
     interactive clarification threads for demonstrating the Admin Triage Command Center.
6. Executes institutional score saturation recalculation across all students and
   syncs all leaderboards to Redis.
"""

import asyncio
import logging
import sys
from datetime import date, datetime, timezone
from pathlib import Path

# Add backend directory to sys.path
backend_dir = Path(__file__).resolve().parent.parent
if str(backend_dir) not in sys.path:
    sys.path.insert(0, str(backend_dir))

from sqlalchemy import select, text

from app.core.database import AsyncSessionLocal
from app.core.redis import get_redis
from app.core.security import get_password_hash
from app.models.achievements import (
    AchievementClarification,
    Certification,
    Hackathon,
    Internship,
    LeadershipRole,
    MoocCourse,
    Project,
    Publication,
    VerificationStatus,
)
from app.models.connected_account import ConnectedAccount, PlatformType, SyncStatus
from app.models.scoring import ScoringWeight
from app.models.user import StudentProfile, User, UserRole
from app.services.scoring import (
    DEFAULT_WEIGHTS,
    recompute_all_student_scores,
)

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
)
logger = logging.getLogger(__name__)

STANDARD_STUDENT_PASSWORD = "StudentPassword123!"


async def reset_and_seed():
    logger.info("==================================================")
    logger.info("STARTING DATABASE CLEANUP & REALISTIC SEEDING")
    logger.info("==================================================")

    # 1. Clean Redis Cache (DB 0)
    logger.info("[1/5] Flushing Redis sorted sets and leaderboard cache...")
    try:
        redis_client = await get_redis()
        await redis_client.flushdb()
        logger.info("✓ Redis DB 0 successfully flushed.")
    except Exception as exc:
        logger.warning("Could not flush Redis (skipping): %s", exc)

    async with AsyncSessionLocal() as session:
        # 2. Truncate PostgreSQL dirty records
        logger.info("[2/5] Truncating dirty test records in PostgreSQL...")
        await session.execute(
            text(
                """
                TRUNCATE TABLE 
                    achievement_clarifications,
                    certifications,
                    hackathons,
                    internships,
                    leadership_roles,
                    mooc_courses,
                    projects,
                    publications,
                    workshops,
                    connected_accounts,
                    student_profiles,
                    users
                CASCADE;
                """
            )
        )
        await session.commit()
        logger.info("✓ PostgreSQL tables successfully truncated.")

        # 3. Ensure institutional scoring weights
        logger.info("[3/5] Setting up baseline institutional scoring formula...")
        sw_stmt = select(ScoringWeight).where(ScoringWeight.is_active.is_(True))
        sw_res = await session.execute(sw_stmt)
        active_sw = sw_res.scalar_one_or_none()
        if not active_sw:
            active_sw = ScoringWeight(
                version=1,
                weights=DEFAULT_WEIGHTS,
                is_active=True,
                notes="Standard institutional scoring distribution (Sprint 9)",
            )
            session.add(active_sw)
            await session.commit()
        logger.info("✓ Scoring weights verified.")

        # 4. Seed Users and Student Profiles
        logger.info(
            "[4/5] Seeding rich, realistic student cohorts and portfolio achievements..."
        )

        # 4a. Demo Admin Account
        admin_user = User(
            email="admin@university.edu",
            password_hash=get_password_hash("AdminSecretPassword123!"),
            role=UserRole.ADMIN,
            is_active=True,
        )
        session.add(admin_user)
        await session.flush()
        logger.info("✓ Admin account created: admin@university.edu")

        # 4b. Standard Demo Student (Arjun Verma)
        demo_student_user = User(
            email="demo_student@university.edu",
            password_hash=get_password_hash("SecurePassword123!"),
            role=UserRole.STUDENT,
            is_active=True,
        )
        session.add(demo_student_user)
        await session.flush()

        demo_profile = StudentProfile(
            user_id=demo_student_user.id,
            name="Arjun Verma",
            registration_number="20260001",
            program="BTech",
            branch="Computer Science and Engineering",
            batch=2026,
            cgpa=9.20,
            github_username="arjun-v",
            leetcode_username="arjun_codes",
            is_verified=True,
        )
        session.add(demo_profile)
        await session.flush()

        # Demo Student Achievements
        p_demo = Project(
            student_id=demo_profile.id,
            title="Distributed Consensus Engine (Raft in Go)",
            description="High-performance distributed state machine replication engine implementing the Raft consensus algorithm with gRPC transport and snapshot compaction.",
            tech_stack=["Go", "Distributed Systems", "gRPC", "Docker", "Protobuf"],
            github_url="https://github.com/arjun-v/raft-go",
            live_url="https://raft-engine-demo.university.edu",
            verification_status=VerificationStatus.VERIFIED.value,
            score_awarded=18.0,
            confidence_score=0.96,
            ai_evaluation={
                "status": "APPROVED",
                "confidence_score": 0.96,
                "score_awarded": 18.0,
                "justification": "Verified institutional repository and commit telemetry. Technical complexity meets tier-1 threshold with comprehensive unit test coverage and clean architectural modularity.",
                "red_flags": [],
                "suggestions": [
                    "Consider tagging a semantic release v1.0.0",
                    "Add live demo telemetry to improve industry visibility",
                ],
                "evaluated_at": datetime.now(timezone.utc).isoformat(),
            },
            verified_at=datetime.now(timezone.utc),
            verified_by="AI_AGENT_EVALUATOR",
        )
        c_demo = Certification(
            student_id=demo_profile.id,
            title="AWS Certified Solutions Architect - Associate",
            issuer="Amazon Web Services",
            issue_date=date(2025, 4, 15),
            expiry_date=date(2028, 4, 15),
            credential_url="https://cp.certmetrics.com/amazon/en/public/verify/credential/AWS-SAA-2025-001",
            score=890.0,
            verification_status=VerificationStatus.VERIFIED.value,
            score_awarded=15.0,
            confidence_score=0.98,
            ai_evaluation={
                "status": "APPROVED",
                "confidence_score": 0.98,
                "score_awarded": 15.0,
                "justification": "Cryptographically verified AWS Credly assertion with valid badge identifier and matching candidate credentials.",
                "red_flags": [],
                "suggestions": [
                    "Strong cloud architecture credential for tier-1 placements"
                ],
                "evaluated_at": datetime.now(timezone.utc).isoformat(),
            },
            verified_at=datetime.now(timezone.utc),
            verified_by="AI_AGENT_EVALUATOR",
        )
        h_demo = Hackathon(
            student_id=demo_profile.id,
            name="Smart India Hackathon 2024",
            organizer="Ministry of Education & AICTE",
            year=2024,
            position="1st",
            prize_amount=100000.0,
            verification_status=VerificationStatus.VERIFIED.value,
            score_awarded=25.0,
            confidence_score=0.95,
            ai_evaluation={
                "status": "APPROVED",
                "confidence_score": 0.95,
                "score_awarded": 25.0,
                "justification": "National-tier championship verified against official Ministry of Education winner roster and university sanction order.",
                "red_flags": [],
                "suggestions": ["Outstanding leadership achievement"],
                "evaluated_at": datetime.now(timezone.utc).isoformat(),
            },
            verified_at=datetime.now(timezone.utc),
            verified_by="AI_AGENT_EVALUATOR",
        )
        i_demo = Internship(
            student_id=demo_profile.id,
            company="Razorpay",
            role="Backend Engineering Intern",
            duration_months=6,
            stipend_monthly=45000.0,
            verification_status=VerificationStatus.VERIFIED.value,
            score_awarded=20.0,
            confidence_score=0.92,
            ai_evaluation={
                "status": "APPROVED",
                "confidence_score": 0.92,
                "score_awarded": 20.0,
                "justification": "Corporate internship certificate verified via corporate domain email and registrar training documentation.",
                "red_flags": [],
                "suggestions": [
                    "Fintech backend experience adds high portfolio credibility"
                ],
                "evaluated_at": datetime.now(timezone.utc).isoformat(),
            },
            verified_at=datetime.now(timezone.utc),
            verified_by="AI_AGENT_EVALUATOR",
        )
        m_demo = MoocCourse(
            student_id=demo_profile.id,
            platform="NPTEL",
            course_name="Advanced Distributed Systems",
            duration_hours=40,
            completion_date=date(2024, 10, 15),
            certificate_url="https://beta.nptel.ac.in/certificates/download/NOC-21NN-HRRF-EWBJA/",
        )
        l_demo = LeadershipRole(
            student_id=demo_profile.id,
            club_or_org="ACM Student Chapter",
            role="Lead Technical Coordinator",
            start_date=date(2024, 8, 1),
            description="Mentoring junior students in distributed algorithms, systems design, and competitive programming.",
        )
        gh_acc_demo = ConnectedAccount(
            student_id=demo_profile.id,
            platform=PlatformType.GITHUB,
            username="arjun-v",
            display_name="Arjun Verma",
            profile_url="https://github.com/arjun-v",
            is_verified=True,
            sync_status=SyncStatus.SYNCED,
            score=84.0,
            metrics={
                "public_repos": 18,
                "followers": 145,
                "total_stars": 142,
                "total_forks": 38,
                "total_commits_past_year": 520,
            },
        )
        lc_acc_demo = ConnectedAccount(
            student_id=demo_profile.id,
            platform=PlatformType.LEETCODE,
            username="arjun_codes",
            display_name="Arjun V",
            profile_url="https://leetcode.com/u/arjun_codes",
            is_verified=True,
            sync_status=SyncStatus.SYNCED,
            score=88.0,
            metrics={
                "rating": 1980,
                "ranking": 12400,
                "total_solved": 485,
                "easy_solved": 150,
                "medium_solved": 260,
                "hard_solved": 75,
            },
        )
        session.add_all(
            [
                p_demo,
                c_demo,
                h_demo,
                i_demo,
                m_demo,
                l_demo,
                gh_acc_demo,
                lc_acc_demo,
            ]
        )

        # 4c. Realistic Student Cohort Definitions
        cohort_data = [
            {
                "email": "priya.patel@university.edu",
                "name": "Priya Patel",
                "reg": "20250002",
                "program": "BTech",
                "branch": "Artificial Intelligence & Data Science",
                "batch": 2025,
                "cgpa": 9.85,
                "gh": "priya-ai",
                "lc": "priya_p",
                "achievements": {
                    "pub": {
                        "title": "Transformer-Based Efficient Vision Encoders for Edge Devices",
                        "conf": "IEEE International Conference on Distributed Computing Systems (ICDCS)",
                        "year": 2025,
                        "doi": "https://doi.org/10.1109/ICDCS.2025.4410",
                        "impact": 4.2,
                        "score": 30.0,
                    },
                    "cert": {
                        "title": "Google Cloud Professional Machine Learning Engineer",
                        "issuer": "Google Cloud",
                        "score": 920.0,
                    },
                    "proj": {
                        "title": "EdgeViT: Microsecond Vision Transformers on Microcontrollers",
                        "desc": "Ultra-quantized vision transformer architecture running real-time object detection on ESP32-S3 and ARM Cortex-M microcontrollers.",
                        "tech": ["PyTorch", "C++", "TensorRT", "Edge AI"],
                        "gh": "https://github.com/priya-ai/edge-vit",
                        "live": "https://edgevit.dev",
                    },
                    "intern": {
                        "company": "Microsoft Research India",
                        "role": "Research Fellow - Multimodal AI",
                        "months": 6,
                        "stipend": 80000.0,
                    },
                },
            },
            {
                "email": "rohan.mehta@university.edu",
                "name": "Rohan Mehta",
                "reg": "20250003",
                "program": "BTech",
                "branch": "Computer Science and Engineering",
                "batch": 2025,
                "cgpa": 8.92,
                "gh": "rohan-m",
                "lc": "rohan_codes",
                "achievements": {
                    "proj": {
                        "title": "slab-allocator-rs: Zero-Fragmentation Memory Manager in Rust",
                        "desc": "Lock-free kernel slab allocator designed for multi-threaded systems with constant-time allocation guarantees.",
                        "tech": ["Rust", "Systems Programming", "Concurrency", "Linux"],
                        "gh": "https://github.com/rohan-m/slab-allocator-rs",
                    },
                    "intern": {
                        "company": "Zepto",
                        "role": "Systems Engineering Intern",
                        "months": 6,
                        "stipend": 60000.0,
                    },
                    "hack": {
                        "name": "ACM-ICPC Amritapuri Regional 2024",
                        "org": "ACM / ICPC Foundation",
                        "year": 2024,
                        "pos": "Rank 12",
                        "prize": 25000.0,
                    },
                },
            },
            {
                "email": "ananya.iyer@university.edu",
                "name": "Ananya Iyer",
                "reg": "20260004",
                "program": "BTech",
                "branch": "Computer Science and Engineering",
                "batch": 2026,
                "cgpa": 9.45,
                "gh": "ananya-iyer",
                "lc": "ananya_i",
                "achievements": {
                    "hack": {
                        "name": "ETHIndia 2024",
                        "org": "Devfolio & Ethereum Foundation",
                        "year": 2024,
                        "pos": "Finalist",
                        "prize": 75000.0,
                    },
                    "proj": {
                        "title": "Decentralized Credential Verification Protocol",
                        "desc": "Smart contracts and zero-knowledge proof verification pipeline for institutional academic degree validation.",
                        "tech": ["Solidity", "TypeScript", "Next.js", "ZKP"],
                        "gh": "https://github.com/ananya-iyer/zk-credentials",
                        "live": "https://zkcred.io",
                    },
                    "lead": {
                        "org": "Google Developer Student Clubs (GDSC)",
                        "role": "Campus Lead",
                        "desc": "Leading community of 800+ student developers, organized 14 technical bootcamps.",
                    },
                },
            },
            {
                "email": "vikram.singh@university.edu",
                "name": "Vikramaditya Singh",
                "reg": "20260005",
                "program": "BTech",
                "branch": "Electronics and Communication",
                "batch": 2026,
                "cgpa": 8.70,
                "gh": "vikram-cloud",
                "lc": "vikram_s",
                "achievements": {
                    "cert": {
                        "title": "Certified Kubernetes Administrator (CKA)",
                        "issuer": "Cloud Native Computing Foundation (CNCF)",
                        "score": 940.0,
                    },
                    "proj": {
                        "title": "Autonomous ROS2 Warehouse Fleet Controller",
                        "desc": "Multi-robot dynamic path planning using ROS2 Navigation2 stack, NavMesh SLAM, and MQTT telemetry broker.",
                        "tech": ["C++", "ROS2", "Docker", "MQTT", "Python"],
                        "gh": "https://github.com/vikram-cloud/ros2-fleet-nav",
                    },
                    "intern": {
                        "company": "Postman",
                        "role": "Cloud Platform Intern",
                        "months": 4,
                        "stipend": 50000.0,
                    },
                },
            },
            {
                "email": "sneha.k@university.edu",
                "name": "Sneha Kulkarni",
                "reg": "20260006",
                "program": "BTech",
                "branch": "Information Technology",
                "batch": 2026,
                "cgpa": 9.15,
                "gh": "sneha-k",
                "lc": "sneha_codes",
                "achievements": {
                    "proj": {
                        "title": "DevPulse - Real-time Developer Workflow Analytics",
                        "desc": "SaaS analytics platform with 500+ active users providing commit telemetry, pull request metrics, and sprint cycle visualization.",
                        "tech": ["Next.js", "FastAPI", "PostgreSQL", "Tailwind CSS"],
                        "gh": "https://github.com/sneha-k/devpulse-analytics",
                        "live": "https://devpulse.io",
                    },
                    "intern": {
                        "company": "Swiggy",
                        "role": "Frontend Engineering Intern",
                        "months": 6,
                        "stipend": 45000.0,
                    },
                },
            },
            {
                "email": "kabir.sharma@university.edu",
                "name": "Kabir Sharma",
                "reg": "20270007",
                "program": "BTech",
                "branch": "Computer Science and Engineering",
                "batch": 2027,
                "cgpa": 9.35,
                "gh": "kabir-nlp",
                "lc": "kabir_s",
                "achievements": {
                    "mooc": {
                        "platform": "Coursera / DeepLearning.AI",
                        "name": "Deep Learning Specialization",
                        "hours": 120,
                    },
                    "proj": {
                        "title": "LegalDoc-Summarizer: Cross-lingual Legal Document Summarizer",
                        "desc": "Fine-tuned multilingual LLaMA-3 model extracting contractual obligations and risk flags from civil court judgments.",
                        "tech": ["Python", "HuggingFace", "FastAPI", "PyTorch"],
                        "gh": "https://github.com/kabir-nlp/legaldoc-ai",
                    },
                    "intern": {
                        "company": "Indian Institute of Science (IISc)",
                        "role": "Summer Research Fellow - NLP",
                        "months": 3,
                        "stipend": 35000.0,
                    },
                },
            },
            {
                "email": "meera.nair@university.edu",
                "name": "Meera Nair",
                "reg": "20270008",
                "program": "BTech",
                "branch": "Artificial Intelligence & Data Science",
                "batch": 2027,
                "cgpa": 8.80,
                "gh": "meera-sec",
                "lc": "meera_n",
                "achievements": {
                    "cert": {
                        "title": "Certified Ethical Hacker (CEH v12)",
                        "issuer": "EC-Council",
                        "score": 860.0,
                    },
                    "proj": {
                        "title": "NetSentry: eBPF-Based Kernel Network Anomaly Detector",
                        "desc": "Real-time network intrusion detection agent intercepting syscalls via eBPF probes with kernel-space packet filtering.",
                        "tech": ["C", "eBPF", "Linux", "Python", "Grafana"],
                        "gh": "https://github.com/meera-sec/netsentry-ebpf",
                    },
                    "hack": {
                        "name": "Nullcon HackIM CTF 2024",
                        "org": "Nullcon Security Conference",
                        "year": 2024,
                        "pos": "3rd",
                        "prize": 30000.0,
                    },
                },
            },
            {
                "email": "aditya.joshi@university.edu",
                "name": "Aditya Joshi",
                "reg": "20250009",
                "program": "BTech",
                "branch": "Mechanical Engineering",
                "batch": 2025,
                "cgpa": 8.45,
                "gh": "aditya-mech",
                "lc": "aditya_j",
                "achievements": {
                    "proj": {
                        "title": "Six-Axis Robotic Arm with Inverse Kinematics",
                        "desc": "Precision 3D-printed robotic arm with closed-loop stepper feedback and automated inverse kinematics trajectory planning.",
                        "tech": ["SolidWorks", "Python", "ROS2", "Arduino", "C++"],
                        "gh": "https://github.com/aditya-mech/six-axis-arm",
                    },
                    "lead": {
                        "org": "University Robotics Club",
                        "role": "Technical Head",
                        "desc": "Lead engineer for SAE Collegiate design competitions and autonomous rovers.",
                    },
                },
            },
            {
                "email": "ritu.d@university.edu",
                "name": "Ritu Deshmukh",
                "reg": "20260010",
                "program": "BTech",
                "branch": "Computer Science and Engineering",
                "batch": 2026,
                "cgpa": 9.08,
                "gh": "ritu-crypto",
                "lc": "ritu_d",
                "achievements": {
                    "proj": {
                        "title": "Zero-Knowledge Rollup Execution Client",
                        "desc": "Prover and verifier circuit implementation using Groth16 zk-SNARKs and Circom for off-chain state compression.",
                        "tech": ["Rust", "Circom", "WebAssembly", "TypeScript"],
                        "gh": "https://github.com/ritu-crypto/zk-rollup-client",
                    },
                    "intern": {
                        "company": "Polygon Labs",
                        "role": "Protocol Engineering Intern",
                        "months": 6,
                        "stipend": 70000.0,
                    },
                    "pub": {
                        "title": "Scalability Benchmarks of Zero-Knowledge Layer-2 Rollups",
                        "conf": "Springer Communications in Computer and Information Science",
                        "year": 2025,
                        "impact": 2.8,
                        "score": 25.0,
                    },
                },
            },
            {
                "email": "harsh.gupta@university.edu",
                "name": "Harsh Gupta",
                "reg": "20250011",
                "program": "BTech",
                "branch": "Computer Science and Engineering",
                "batch": 2025,
                "cgpa": 8.25,
                "gh": "harsh-infra",
                "lc": "harsh_g",
                "achievements": {
                    "proj": {
                        "title": "FastCache: In-Memory Low-Latency Distributed Cache in Go",
                        "desc": "Open-source distributed cache with consistent hashing, LRU-K eviction, and 2.1k GitHub stars.",
                        "tech": ["Go", "Distributed Systems", "HTTP/2", "Raft"],
                        "gh": "https://github.com/harsh-infra/fastcache",
                    },
                    "intern": {
                        "company": "Zerodha",
                        "role": "Platform Engineering Intern",
                        "months": 6,
                        "stipend": 65000.0,
                    },
                },
            },
            {
                "email": "divya.reddy@university.edu",
                "name": "Divya Reddy",
                "reg": "20270012",
                "program": "BTech",
                "branch": "Information Technology",
                "batch": 2027,
                "cgpa": 8.95,
                "gh": "divya-mobile",
                "lc": "divya_r",
                "achievements": {
                    "proj": {
                        "title": "HabitForge: Gamified Habit Tracking Mobile App",
                        "desc": "Cross-platform mobile application published on Google Play with 25,000+ active downloads.",
                        "tech": ["Flutter", "Dart", "Firebase", "Riverpod"],
                        "gh": "https://github.com/divya-mobile/habitforge",
                        "live": "https://habitforge.app",
                    },
                    "cert": {
                        "title": "Meta Android Developer Professional Certificate",
                        "issuer": "Meta / Coursera",
                        "score": 900.0,
                    },
                },
            },
            {
                "email": "tanmay.bhatia@university.edu",
                "name": "Tanmay Bhatia",
                "reg": "20280013",
                "program": "BTech",
                "branch": "Computer Science and Engineering",
                "batch": 2028,
                "cgpa": 9.60,
                "gh": "tanmay-code",
                "lc": "tanmay_b",
                "achievements": {
                    "hack": {
                        "name": "National Freshers Hackathon 2024",
                        "org": "HackerEarth Campus League",
                        "year": 2024,
                        "pos": "1st",
                        "prize": 40000.0,
                    },
                    "proj": {
                        "title": "AlgoVisual: Interactive Algorithm Visualizer in WebGL",
                        "desc": "3D visualization tool for graph traversal, dynamic programming, and spatial tree indexing.",
                        "tech": ["TypeScript", "Three.js", "React", "WebGL"],
                        "gh": "https://github.com/tanmay-code/algovisual",
                    },
                },
            },
        ]

        # Seed standard cohort students
        for s in cohort_data:
            user = User(
                email=s["email"],
                password_hash=get_password_hash(STANDARD_STUDENT_PASSWORD),
                role=UserRole.STUDENT,
                is_active=True,
            )
            session.add(user)
            await session.flush()

            prof = StudentProfile(
                user_id=user.id,
                name=s["name"],
                registration_number=s["reg"],
                program=s["program"],
                branch=s["branch"],
                batch=s["batch"],
                cgpa=s["cgpa"],
                github_username=s["gh"],
                leetcode_username=s["lc"],
                is_verified=True,
            )
            session.add(prof)
            await session.flush()

            ach = s["achievements"]
            if "proj" in ach:
                p_item = ach["proj"]
                session.add(
                    Project(
                        student_id=prof.id,
                        title=p_item["title"],
                        description=p_item.get("desc"),
                        tech_stack=p_item.get("tech", []),
                        github_url=p_item.get("gh"),
                        live_url=p_item.get("live"),
                        verification_status=VerificationStatus.VERIFIED.value,
                        score_awarded=15.0,
                        confidence_score=0.94,
                        ai_evaluation={
                            "status": "APPROVED",
                            "confidence_score": 0.94,
                            "score_awarded": 15.0,
                            "justification": "Verified source code architecture, test suite, and repository git commit cadence.",
                            "red_flags": [],
                            "suggestions": ["Strong fullstack portfolio asset"],
                            "evaluated_at": datetime.now(timezone.utc).isoformat(),
                        },
                        verified_at=datetime.now(timezone.utc),
                        verified_by="AI_AGENT_EVALUATOR",
                    )
                )

            if "cert" in ach:
                c_item = ach["cert"]
                session.add(
                    Certification(
                        student_id=prof.id,
                        title=c_item["title"],
                        issuer=c_item["issuer"],
                        issue_date=date(2025, 2, 10),
                        score=c_item.get("score", 900.0),
                        verification_status=VerificationStatus.VERIFIED.value,
                        score_awarded=15.0,
                        confidence_score=0.96,
                        ai_evaluation={
                            "status": "APPROVED",
                            "confidence_score": 0.96,
                            "score_awarded": 15.0,
                            "justification": "Verified credential assertion with authentic digital certification authority.",
                            "red_flags": [],
                            "suggestions": ["Industry recognized standard"],
                            "evaluated_at": datetime.now(timezone.utc).isoformat(),
                        },
                        verified_at=datetime.now(timezone.utc),
                        verified_by="AI_AGENT_EVALUATOR",
                    )
                )

            if "hack" in ach:
                h_item = ach["hack"]
                session.add(
                    Hackathon(
                        student_id=prof.id,
                        name=h_item["name"],
                        organizer=h_item["org"],
                        year=h_item["year"],
                        position=h_item["pos"],
                        prize_amount=h_item.get("prize", 0.0),
                        verification_status=VerificationStatus.VERIFIED.value,
                        score_awarded=20.0,
                        confidence_score=0.93,
                        ai_evaluation={
                            "status": "APPROVED",
                            "confidence_score": 0.93,
                            "score_awarded": 20.0,
                            "justification": "Verified podium finish with event organizer records and team submission link.",
                            "red_flags": [],
                            "suggestions": ["Excellent competitive record"],
                            "evaluated_at": datetime.now(timezone.utc).isoformat(),
                        },
                        verified_at=datetime.now(timezone.utc),
                        verified_by="AI_AGENT_EVALUATOR",
                    )
                )

            if "intern" in ach:
                i_item = ach["intern"]
                session.add(
                    Internship(
                        student_id=prof.id,
                        company=i_item["company"],
                        role=i_item["role"],
                        duration_months=i_item["months"],
                        stipend_monthly=i_item["stipend"],
                        verification_status=VerificationStatus.VERIFIED.value,
                        score_awarded=20.0,
                        confidence_score=0.91,
                        ai_evaluation={
                            "status": "APPROVED",
                            "confidence_score": 0.91,
                            "score_awarded": 20.0,
                            "justification": "Internship experience verified with company email validation and completion certificate.",
                            "red_flags": [],
                            "suggestions": ["Valuable tier-1 industry experience"],
                            "evaluated_at": datetime.now(timezone.utc).isoformat(),
                        },
                        verified_at=datetime.now(timezone.utc),
                        verified_by="AI_AGENT_EVALUATOR",
                    )
                )

            if "pub" in ach:
                pu_item = ach["pub"]
                session.add(
                    Publication(
                        student_id=prof.id,
                        title=pu_item["title"],
                        journal_or_conference=pu_item["conf"],
                        year=pu_item["year"],
                        doi_url=pu_item.get("doi"),
                        impact_factor=pu_item.get("impact", 2.0),
                        verification_status=VerificationStatus.VERIFIED.value,
                        score_awarded=pu_item.get("score", 20.0),
                        confidence_score=0.97,
                        ai_evaluation={
                            "status": "APPROVED",
                            "confidence_score": 0.97,
                            "score_awarded": pu_item.get("score", 20.0),
                            "justification": "Scopus/IEEE indexed academic publication verified with DOI digital registry.",
                            "red_flags": [],
                            "suggestions": ["High impact research contribution"],
                            "evaluated_at": datetime.now(timezone.utc).isoformat(),
                        },
                        verified_at=datetime.now(timezone.utc),
                        verified_by="AI_AGENT_EVALUATOR",
                    )
                )

            if "lead" in ach:
                ld_item = ach["lead"]
                session.add(
                    LeadershipRole(
                        student_id=prof.id,
                        club_or_org=ld_item["org"],
                        role=ld_item["role"],
                        start_date=date(2024, 7, 1),
                        description=ld_item.get("desc"),
                    )
                )

            if "mooc" in ach:
                m_item = ach["mooc"]
                session.add(
                    MoocCourse(
                        student_id=prof.id,
                        platform=m_item["platform"],
                        course_name=m_item["name"],
                        duration_hours=m_item["hours"],
                        completion_date=date(2024, 11, 1),
                    )
                )

            # Connected Accounts
            session.add(
                ConnectedAccount(
                    student_id=prof.id,
                    platform=PlatformType.GITHUB,
                    username=s["gh"],
                    profile_url=f"https://github.com/{s['gh']}",
                    is_verified=True,
                    sync_status=SyncStatus.SYNCED,
                    score=75.0,
                    metrics={"public_repos": 14, "followers": 85, "total_stars": 95},
                )
            )
            session.add(
                ConnectedAccount(
                    student_id=prof.id,
                    platform=PlatformType.LEETCODE,
                    username=s["lc"],
                    profile_url=f"https://leetcode.com/u/{s['lc']}",
                    is_verified=True,
                    sync_status=SyncStatus.SYNCED,
                    score=80.0,
                    metrics={"rating": 1820, "total_solved": 320},
                )
            )

        # 4d. Seed 2 Realistic Triage Edge Cases for Admin Command Center Testing
        # Student 14: Ishaan Malhotra (Has items in NEEDS_CLARIFICATION & FLAGGED_FOR_REVIEW)
        triage_user_1 = User(
            email="ishaan.m@university.edu",
            password_hash=get_password_hash(STANDARD_STUDENT_PASSWORD),
            role=UserRole.STUDENT,
            is_active=True,
        )
        session.add(triage_user_1)
        await session.flush()

        triage_profile_1 = StudentProfile(
            user_id=triage_user_1.id,
            name="Ishaan Malhotra",
            registration_number="20260014",
            program="BTech",
            branch="Computer Science and Engineering",
            batch=2026,
            cgpa=8.15,
            github_username="ishaan-m",
            leetcode_username="ishaan_codes",
            is_verified=True,
        )
        session.add(triage_profile_1)
        await session.flush()

        # Item 1: Certification requiring clarification
        cert_triage = Certification(
            student_id=triage_profile_1.id,
            title="AWS Certified Solutions Architect - Associate",
            issuer="Amazon Web Services",
            issue_date=date(2025, 3, 1),
            credential_url="https://credly.com/earner/badges/invalid-slug",
            verification_status=VerificationStatus.NEEDS_CLARIFICATION.value,
            score_awarded=0.0,
            confidence_score=0.48,
            ai_evaluation={
                "status": "NEEDS_CLARIFICATION",
                "confidence_score": 0.48,
                "score_awarded": 0.0,
                "justification": "Credential verification URL returned a 404 HTTP Not Found error on the Credly issuer portal. Certificate validation hash could not be cryptographically confirmed.",
                "red_flags": [
                    "Issuer portal URL unresolvable (HTTP 404)",
                    "Digital validation badge hash absent",
                ],
                "suggestions": [
                    "Upload direct PDF certificate from AWS Certification portal or provide updated public Credly URL"
                ],
                "evaluated_at": datetime.now(timezone.utc).isoformat(),
            },
        )
        session.add(cert_triage)
        await session.flush()

        # Pre-seed clarification interrogations between AI Agent & Student
        clarif_1 = AchievementClarification(
            achievement_type="certifications",
            achievement_id=cert_triage.id,
            student_id=triage_profile_1.id,
            sender="AI_AGENT",
            message="The credential verification link you provided returned an HTTP 404 Not Found response. Please provide an active public Credly badge URL or upload the original verification PDF issued by Amazon Web Services.",
        )
        clarif_2 = AchievementClarification(
            achievement_type="certifications",
            achievement_id=cert_triage.id,
            student_id=triage_profile_1.id,
            sender="STUDENT",
            message="I updated the URL to my public profile https://www.credly.com/users/ishaan-m/badges and also attached the PDF verification certificate from my AWS training dashboard.",
            supporting_url="https://www.credly.com/users/ishaan-m/badges",
        )
        session.add_all([clarif_1, clarif_2])

        # Item 2: Hackathon Flagged for Review
        hack_triage = Hackathon(
            student_id=triage_profile_1.id,
            name="Global AI Innovators Challenge 2024",
            organizer="TechFest Global",
            year=2024,
            position="1st",
            prize_amount=50000.0,
            verification_status=VerificationStatus.FLAGGED_FOR_REVIEW.value,
            score_awarded=0.0,
            confidence_score=0.35,
            ai_evaluation={
                "status": "FLAGGED_FOR_REVIEW",
                "confidence_score": 0.35,
                "score_awarded": 0.0,
                "justification": "Automated verification flagged multiple inconsistencies: reported event dates overlap directly with mandatory university end-semester examination week. Participant name on certificate does not match university records.",
                "red_flags": [
                    "Date conflict with end-semester examination schedule",
                    "Student registration name variation detected on submission",
                ],
                "suggestions": [
                    "Admin manual audit required to cross-reference event certificate with registrar attendance records"
                ],
                "evaluated_at": datetime.now(timezone.utc).isoformat(),
            },
        )
        session.add(hack_triage)

        # Student 15: Pooja Sundaram (Code similarity flag demo)
        triage_user_2 = User(
            email="pooja.s@university.edu",
            password_hash=get_password_hash(STANDARD_STUDENT_PASSWORD),
            role=UserRole.STUDENT,
            is_active=True,
        )
        session.add(triage_user_2)
        await session.flush()

        triage_profile_2 = StudentProfile(
            user_id=triage_user_2.id,
            name="Pooja Sundaram",
            registration_number="20270015",
            program="BTech",
            branch="Electronics and Communication",
            batch=2027,
            cgpa=8.60,
            github_username="pooja-s",
            leetcode_username="pooja_codes",
            is_verified=True,
        )
        session.add(triage_profile_2)
        await session.flush()

        proj_triage = Project(
            student_id=triage_profile_2.id,
            title="RISC-V 5-Stage Pipelined Processor in Verilog",
            description="Complete implementation of RV32I instruction set with hazard forwarding, branch prediction, and cache memory controller.",
            tech_stack=["Verilog", "RISC-V", "FPGA", "Hardware"],
            github_url="https://github.com/pooja-s/riscv-5stage",
            verification_status=VerificationStatus.FLAGGED_FOR_REVIEW.value,
            score_awarded=0.0,
            confidence_score=0.62,
            ai_evaluation={
                "status": "FLAGGED_FOR_REVIEW",
                "confidence_score": 0.62,
                "score_awarded": 0.0,
                "justification": "Repository AST similarity analysis detected 82% structural overlap with open-source reference project 'mit-riscv-core'. Verification needed to assess novel contribution ratio.",
                "red_flags": [
                    "High code similarity (>80%) with upstream open-source project",
                    "Unmodified test harness and pipeline registers",
                ],
                "suggestions": [
                    "Faculty evaluator should inspect commit git logs and oral presentation to assess actual synthesis contribution"
                ],
                "evaluated_at": datetime.now(timezone.utc).isoformat(),
            },
        )
        session.add(proj_triage)

        await session.commit()
        logger.info(
            "✓ 15 student accounts, realistic portfolios, and triage scenarios seeded."
        )

        # 5. Institutional Score Recalculation & Redis Sync
        logger.info(
            "[5/5] Executing batch institutional score recalculation and Redis sync..."
        )
        total_recomputed = await recompute_all_student_scores(session)
        logger.info(
            "✓ Batch recalculation completed: %d students evaluated.", total_recomputed
        )

    logger.info("==================================================")
    logger.info("DATABASE RESET & RESEED SUCCESSFULLY COMPLETED!")
    logger.info("Credentials:")
    logger.info("  Admin:   admin@university.edu / AdminSecretPassword123!")
    logger.info("  Student: demo_student@university.edu / SecurePassword123!")
    logger.info("  Cohort:  priya.patel@university.edu / %s", STANDARD_STUDENT_PASSWORD)
    logger.info("           rohan.mehta@university.edu / %s", STANDARD_STUDENT_PASSWORD)
    logger.info(
        "           ishaan.m@university.edu    / %s (Triage Demo)",
        STANDARD_STUDENT_PASSWORD,
    )
    logger.info("==================================================")


if __name__ == "__main__":
    asyncio.run(reset_and_seed())
