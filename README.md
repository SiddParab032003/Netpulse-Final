# NetPulse Capstone Collection

This repository contains eight standalone learning projects. Each folder is a
snapshot of one capstone level; the FastAPI projects build on one another, while
Hands-on 8 is an independent Django implementation. Start in the folder for the
level you want to run and follow that folder's README.

## Projects

| Folder | Capstone | Main topics |
| --- | --- | --- |
| `hands-on-01/` | Network Monitoring Architecture | FastAPI layers, in-memory repository, offline alerts, pytest |
| `hands-on-02/` | Python Backend Fundamentals | Protocols, summaries, domain exceptions, simulated async I/O |
| `hands-on-03/` | SQLite Persistence and Runtime | SQLAlchemy persistence and application lifecycle |
| `hands-on-04/` | Structured Logging and Request Tracing | JSON logs, request IDs, tracing |
| `hands-on-05/` | Advanced FastAPI and React Dashboard | Device queries, seed data, React inventory dashboard |
| `hands-on-06/` | NetPulse React Device Management | Incremental device-management dashboard work |
| `hands-on-07/` | Advanced SQLite Analytics | SQL analytics, alert insights, React visualizations |
| `hands-on-08/` | Django Fundamentals and Admin | Independent Django ORM, Admin, templates, seed command |

## Run a project

Projects 1-7 use Python. From the selected `hands-on-NN` folder, create a
virtual environment, install that folder's `requirements.txt`, and follow its
README for the exact commands. Projects 5-7 also have a `frontend/` directory;
run its npm commands from that directory. Hands-on 8 uses its own Django
environment and SQLite database; its README has the migration and server steps.

Do not run commands from this repository root unless a project README explicitly
says to. The projects are intentionally kept in separate folders because their
Python dependencies, database behavior, and application entry points differ.
Hands-on 1-2 use in-memory storage, Hands-on 3-7 use their own FastAPI/SQLite
project snapshots, and Hands-on 8 uses a separate Django SQLite database.

## Source snapshots

The snapshots were taken from the public repositories below at the milestone
commits for each level:

- Hands-on 1: [Netpulse---Day-1](https://github.com/SiddParab032003/Netpulse---Day-1)
- Hands-on 2: [Netpulse---Day-2-Phase2](https://github.com/SiddParab032003/Netpulse---Day-2-Phase2)
- Hands-on 3-4: [Netpulse---Day-3-Phase2-structure-logging](https://github.com/SiddParab032003/Netpulse---Day-3-Phase2-structure-logging)
- Hands-on 5-7: [Netpulse---Day-5-Phase4-React](https://github.com/SiddParab032003/Netpulse---Day-5-Phase4-React)
- Hands-on 8: [Netpulse---8](https://github.com/SiddParab032003/Netpulse---8)