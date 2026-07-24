import { useState, useEffect } from 'react'
import './AirSynth.css'

// We run this frontend from port 5173 using Vite, which is separate from the backend which is ran on port 8000

function App() {
  // Define states
  const [recording, setRecording] = useState(false) // states to hold recording info; initially not recording (false)
  const [currentNote1, setCurrentNote1] = useState("");
  const [currentNote2, setCurrentNote2] = useState("");
  const [currentVolume1, setCurrentVolume1] = useState(0);
  const [currentVolume2, setCurrentVolume2] = useState(0);
  const [loggedIn, setLoggedIn] = useState(false); // holds whether we're logged in or not, default to not logged in
  const [streamKey, setStreamKey] = useState(Date.now()); // key for when to update the date for our stream that we're refreshing
  const [showRegister, setShowRegister] = useState(false); // holds whether we're on the register page or not
  const [registerSuccessMessage, setRegisterSuccessMessage] = useState(""); // for successful account creation
  const [username, setUsername] = useState(""); // set states for username/password
  const [password, setPassword] = useState(""); 
  const [error, setError] = useState(""); // error state for if login didn't work
  const [userID, setUserID] = useState(""); // to hold user's id for future database entry gathering
  const [totalMinutes, setTotalMinutes] = useState(0);

  // Define functions to update states
  const toggleRecording = async () => {
    if (!recording) {
      await fetch("http://localhost:8000/record/start", { method: "POST", });
    }
    else {
      await fetch("http://localhost:8000/record/stop", { method: "POST", });
    }
    setRecording(!recording); // Either way, toggle the current state
  };

  const playRecording = async () => {
    await fetch("http://localhost:8000/record/play", { method: "POST", });
  };

  const startSong = async () => {
    try {
      await fetch("http://localhost:8000/start_song", { method: "POST" });
    } catch (error) {
      console.error("Error starting song:", error);
    }
  };

  const login = async () => {
    const result = await fetch("http://localhost:8000/login", {
      method: "POST",
      headers: {"Content-Type": "application/json",},
      body: JSON.stringify({ username, password, }), // Sending username and password to the backend via POST request
    });

    const data = await result.json(); // extract the json from the response, waiting until it's done

    if (!result.ok) { // if the result didn't return properly, that means we raised an exception from user/pass not working
      setError(data.detail); // set the error message so we can display it on the login screen
      return;
    }

    // Otherwise, we had no error, and we can safely log in now
    setError("");
    setUsername(data.username); // update it once and for all before moving to the dashboard
    setUserID(data.user_id); // set the user's id for future db entry gathering 
    setStreamKey(Date.now()); // Generate exactly one new timestamp
    setLoggedIn(true); // we are now logged in
  };

  const register = async () => {
    const result = await fetch("http://localhost:8000/register", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ username, password }),
    });

    const data = await result.json();

    if (!result.ok) { // This should never return an application-related error, registering should always work
      setError(data.detail);
      return;
    }

    setError("");
    setRegisterSuccessMessage("You've successfully registered your account!"); // Don't go back to login page until they click back on it
  };

  const logout = async () => { 
    await fetch("http://localhost:8000/logout", { // call the logout endpoint to update the backend to turn cam off
      method: "POST",
    });

    // Reseting all states to default
    setLoggedIn(false);
    setShowRegister(false);
    setRegisterSuccessMessage("");
    setUserID("");
    setUsername("");
    setPassword("");
    setError("");
    setTotalMinutes(0);
    setRecording(false);
    setCurrentNote1("");
    setCurrentNote2("");
    setCurrentVolume1(0);
    setCurrentVolume2(0);
  };

  // useEffect to display the current note continuously while the component mounts
  useEffect(() => {
    const freqToNote: Record<number, string> = { // map from key value -> note
      0: "C",
      1: "C#",
      2: "D",
      3: "D#",
      4: "E",
      5: "F",
      6: "F#",
      7: "G",
      8: "G#",
      9: "A",
      10: "A#",
      11: "B",
      12: "C",
    };

    // Tells the browser to run this function repeatedly every X milliseconds
    const interval = setInterval(async () => {
      const res = await fetch("http://localhost:8000/current_stats");
      const { note1, note2, volume1, volume2 } = await res.json(); // note is the frequency from FastAPI
      setCurrentNote1(freqToNote[note1] ?? ""); // if note was none, return "", otherwise return the note mapping
      setCurrentNote2(freqToNote[note2] ?? "");
      setCurrentVolume1(volume1);
      setCurrentVolume2(volume2);
    }, 75); // 15 times/sec

    // Cleanup code for when React removes the component (i.e. we close the app)
    return () => clearInterval(interval);
  }, []);   // empty dep. array = only run once on mount

  // useEffect to poll the database that the backend constantly updates in the generate_frames loop
  useEffect(() => {
    if (!loggedIn) return; // Only do it if we're logged in

    const fetchUserStats = async () => {
      const res = await fetch(`http://localhost:8000/user_stats`);
      const data = await res.json();
      setTotalMinutes(Math.floor(data.total_minutes_played));
    };

    fetchUserStats(); // call once immediately so it accurately reflects time before waiting for first call

    const interval = setInterval(fetchUserStats, 60000); // Once per minute aka 60000 milliseconds

    return () => clearInterval(interval);
  }, [loggedIn, userID]);


  // ---------- Main component flow ----------
  // ----- Login/Register -----
  if (loggedIn == false) { // if we aren't logged in yet, show the login screen
    if (showRegister == true) { // if we clicked on register, show that screen
      return (
        <div className='login-screen'>
          <h1> AirSynth </h1>

          <h2> Register your AirSynth account! </h2>

          <div className='login-card'>
            {/* Same fields as login screen, including errors just incase a non-login based error happens*/}
            {error && <p className="error">{error}</p>}
            {registerSuccessMessage && <p className='success-message'>{registerSuccessMessage}</p>}

            <input
              type="text"
              placeholder="Username"
              value={username}
              onChange={(e) => setUsername(e.target.value)}
            />

            <input
              type="password"
              placeholder="Password"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
            />

            {/* Button to initiate register */}
            <button onClick={register}>
              Register
            </button>
            <p> Already have an account?{" "}
              <button onClick={() => { setShowRegister(false); setUsername(""); setPassword(""); setError(""); setRegisterSuccessMessage(""); } }> {/* update state -> goto login page and reset login stuff, including success message */}
                Login to your account
              </button>
            </p>
          </div>
        </div>
      );
    }
    else { // otherwise show normal login screen
      return (
        <div className='login-screen'>
          <h1> AirSynth </h1>

          <h2> Login to your AirSynth account! </h2>

          <div className='login-card'>
            {/* Only display this if we had an error logging in*/}
            {error && <p className="error">{error}</p>}

            {/* Input fields for username and password*/}
            <input
              type="text"
              placeholder="Username"
              value={username}
              onChange={(e) => setUsername(e.target.value)}
            />

            <input
              type="password"
              placeholder="Password"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
            />

            {/* Button to initiate login attempt*/}
            <button onClick={login}>
              Login
            </button>
            <p> Don't have an account?{" "} {/* force an invisible text space */}
              <button onClick={() => { setShowRegister(true); setUsername(""); setPassword(""); setError(""); } }> {/* update state -> goto reg. page and reset login info */}
                Create a free account here
              </button>
            </p>
          </div>
        </div>
      );
    }
  }

  // ----- Dashboard -----
  return ( // Otherwise display the main dashboard
    <div className="synth-container">
      {/* Version text in UL corner */}
      <div className="version-tag">
        Version 1.1
      </div>

      {/* Help Menu in the UR */}
      <div className="help-container">
        <div className="help-icon">
          <span className="question-mark">?</span> How to use AirSynth
        </div>
        <div className="help-tooltip">
          <ul>
            <li><strong>Horizontal Motion:</strong> Controls the frequency from C4 to C5.</li>
            <li><strong>Vertical Motion & Palm Width:</strong> Adjusts the volume.</li>
            <li><strong>Closing Hand:</strong> Bring your fingers to your thumb to stop the notes.</li>
            <li><strong>Volume Panel:</strong> Displays the relative volume for both hands.</li>
            <li><strong>Note Panel:</strong> Displays which note(s) you are currently playing.</li>
            <li><strong>Start Song:</strong> Play an interactive song by following on-screen bubbles.</li>
            <li><strong>Record & Play:</strong> Click record to save your audio, and play to listen back!</li>
          </ul>
        </div>
      </div>
      
      <h1> AirSynth </h1> {/* Title */}

      <div className="tooltip-container">
        <button className="song-button" onClick={startSong}>
          Start Song 🎵
        </button>
        <span className="tooltip-bubble">
          Play a song by following the indicated bubbles on your screen!
        </span>
      </div>
      
      <div className="note-panel"> {/* Note/volumen panels */}
        <h2>Note Panel</h2>
          <div className="note-display">
            {currentNote1 || "--"} {currentNote2 || "--"} 
          </div>
      </div>

      <div className="right-panel">
        <div className="volume-panel">
          <h2>Volume Panel</h2>

          <div className="volume-bars">
            <div className="volume-bar">
              <div
                className="volume-fill"
                style={{
                  height: `${Math.min(Math.max(currentVolume1, 0), 1) * 100}%`
                }}
              />
            </div>

            <div className="volume-bar">
              <div
                className="volume-fill"
                style={{
                  height: `${Math.min(Math.max(currentVolume2, 0), 1) * 100}%`
                }}
              />
            </div>
          </div>
        </div>
      </div>

      {/* Live video player inside this image tag! It listens to port 8000 which also needs to be running */}
      <div className="camera-feed">
         
        {loggedIn && ( 
          <img 
            // Append the current time of login to force a fresh stream connection so we dont freeze
            src={`http://localhost:8000/video_feed?timestamp=${streamKey}`} 
            alt="Camera Stream" 
            width="640" 
            height="480"
          />
        )}

      </div>
      
      <div className="controls">
        {/* Record button */}
        <button className="recordButton" onClick={toggleRecording} >  
          {recording ? "■ Stop Recording" : "● Record Audio"}
        </button>

        {/* Play button */}
        <button className="playRecordingButton" onClick={playRecording}>  
          Play Recording 🕪
        </button>
      </div>

      <p className="welcome-message">
        Good {new Date().getHours() < 12 ? "morning" : "afternoon"}, {username}! You've played AirSynth for {totalMinutes} minutes.
      </p>

      <button className="logout-button" onClick={logout}>
        Log Out
      </button>

    </div>
  );
}

export default App
