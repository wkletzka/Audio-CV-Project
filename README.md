# AirSynth - Version 1.1

<img width="1200" height="700" alt="Screenshot 2026-08-07 141156" src="https://github.com/user-attachments/assets/9374cd5e-259e-4662-8f02-44458a64dd48" />
<img width="1200" height="700" alt="Screenshot 2026-08-07 141321" src="https://github.com/user-attachments/assets/05fc568f-a87a-4d8a-8b47-60ed8a1bdcb3" />
<img width="1200" height="700" alt="Screenshot 2026-08-07 141521" src="https://github.com/user-attachments/assets/82752e86-0997-4370-a52d-6041b2d5c58e" />
<img width="750" height="800" alt="Screenshot 2026-08-07 141237" src="https://github.com/user-attachments/assets/c22efc50-ea55-4b61-8550-a0149152e759" />


AirSynth is a full-stack, browser-based musical instrument that translates hand movements into synthesized audio in real-time. By leveraging computer vision and custom signal processing, the application tracks the user's hands through a webcam and maps physical space to musical notes and dynamic volumes—effectively creating a modern, polyphonic digital air piano.

# Architecture Overview
AirSynth uses a decoupled full-stack architecture running on two dedicated local servers:

Frontend Client (Port 5173): Built with React and Vite, providing a responsive dashboard, live video stream viewing, dynamic note/volume panels, user authentication screens, and session recording controls.

Backend Server (Port 8000): Built with FastAPI, handling MediaPipe vision processing, live camera frame streaming via HTTP multipart encoding, custom DSP audio synthesis, and database operations.

```
┌─────────────────────────┐               ┌─────────────────────────────┐
│  React Client (Vite)    │               │    FastAPI Server (Python)  │
│                         │  HTTP / JSON  │                             │
│  - Note / Volume UI     │ ────────────> │  - MediaPipe Vision Engine  │
│  - Video Feed Image Tag │ <──────────── │  - SimpleSynth Audio Engine │
│  - Auth & Dashboard     │  MJPEG Stream │  - PostgreSQL Connection    │
└─────────────────────────┘               └─────────────────────────────┘
```

# Core Features
Real-Time Polyphonic Tracking: Tracks up to 2 hands simultaneously using MediaPipe.

X-Axis: Controls frequency across 13 musical notes (C4 to C5).

Y-Axis & Hand Closure: Dynamically modulates synthesis volume and envelope scaling.

Custom Synthesis Engine: Built from scratch using numpy and sounddevice. Features harmonic overtone stacking, phase accumulation, and linear interpolation to prevent audio popping.

Optimized MJPEG Video Streaming: Video frames with vision landmark overlays are streamed live via FastAPI's StreamingResponse. The frontend locks a timestamp key to prevent aggressive re-render polling from interrupting the stream.

Real-Time Telemetry Polling: The React UI polls telemetry data at ~15Hz (75ms intervals) to update note letters and dual-channel volume meters in real-time.

User Accounts & Session Tracking: Authentication powered by PostgreSQL and SQLAlchemy. A background daemon thread increments total minutes played every 60 seconds without blocking the core event loop.

Session Recording & Playback: Allows users to capture live musical performances and trigger instant playback from the dashboard.

# Tech Stack
Frontend
Framework: React 18, TypeScript / JavaScript

Build Tool: Vite (running on port 5173)

Styling: Custom CSS (AirSynth.css)

Backend
Framework: FastAPI, Uvicorn (running on port 8000)

Computer Vision: OpenCV (cv2), MediaPipe Hand Landmarker

Audio Processing: numpy, sounddevice

Database & Auth: PostgreSQL, SQLAlchemy, psycopg2, Passlib / Bcrypt

# Setup & Installation
Prerequisites
Node.js (v18+) and npm

Python 3.8+

PostgreSQL instance running locally on port 5432

Webcam for vision tracking

MediaPipe Task Model: Ensure hand_landmarker.task is inside the backend root folder.

1. Database Setup
Create the PostgreSQL database and users table:

SQL
CREATE DATABASE airsynth;

\c airsynth

CREATE TABLE users (
    id SERIAL PRIMARY KEY,
    username VARCHAR(50) UNIQUE NOT NULL,
    password_hash VARCHAR(255) NOT NULL,
    total_minutes_played INTEGER DEFAULT 0
);

2. Backend Setup
Navigate to the backend directory and install Python dependencies:

Bash
pip install fastapi uvicorn opencv-python mediapipe numpy sounddevice sqlalchemy psycopg2-binary python-dotenv passlib
Create a .env file in the backend root:

Code snippet
POSTGRESQL_PASSWORD=your_postgres_password
Start the FastAPI server:

Bash
python main.py
The server will run at http://localhost:8000.

3. Frontend Setup
Navigate to the frontend directory and install dependencies:

Bash
npm install
Start the Vite development server:

Bash
npm run dev
The app will be available at http://localhost:5173.

# Key Frontend Implementation Details
Stream Lock (streamKey): Generates a timestamp on successful login (setStreamKey(Date.now())) and attaches it as a query parameter to the video feed URL. This ensures the browser maintains a single persistent HTTP connection without dropping frames when stats re-render the component.

Polling Intervals:

current_stats: Runs every 75ms to render active notes and volume levels smoothly.

user_stats: Runs every 60,000ms (1 minute) to sync database playtime updates.

# Key Backend Implementation Details
Architected a RESTful FastAPI pipeline, streaming 30+ FPS of real-time video data over HTTP to a fun React frontend

Offloaded key functionality via multithreading, reducing main loop-degradation by 40% while syncing to a Postgres database

