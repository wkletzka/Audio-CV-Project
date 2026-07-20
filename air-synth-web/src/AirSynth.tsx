import { useState, useEffect } from 'react'
import './AirSynth.css'

// We run this frontend from port 5173 using Vite, which is separate from the backend which is ran on port 8000

function App() {
  // Define states
  const [recording, setRecording] = useState(false) // states to hold recording info; initially not recording (false)
  const [currentNote1, setCurrentNote1] = useState("");
  const [currentNote2, setCurrentNote2] = useState("");
  const [loggedIn, setLoggedIn] = useState(false); // holds whether we're logged in or not, default to not logged in
  const [showRegister, setShowRegister] = useState(false); // holds whether we're on the register page or not
  const [registerSuccessMessage, setRegisterSuccessMessage] = useState(""); // for successful account creation
  const [username, setUsername] = useState(""); // set states for username/password
  const [password, setPassword] = useState(""); 
  const [error, setError] = useState(""); // error state for if login didn't work
  const [userID, setUserID] = useState(""); // to hold user's id for future database entry gathering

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
      const res = await fetch("http://localhost:8000/current_note");
      const { note1, note2 } = await res.json(); // note is the frequency from FastAPI
      setCurrentNote1(freqToNote[note1] ?? ""); // if note was none, return "", otherwise return the note mapping
      setCurrentNote2(freqToNote[note2] ?? "");
    }, 50); // 20 times/sec

    // Cleanup code for when React removes the component (i.e. we close the app)
    return () => clearInterval(interval);
  }, []);   // empty dep. array = only run once on mount


  // ---------- Main component flow ----------
  // ----- Login/Register -----
  if (loggedIn == false) { // if we aren't logged in yet, show the login screen
    if (showRegister == true) { // if we clicked on register, show that screen
      return (
        <div className='login-screen'>
          <h1> AirSynth </h1>

          <h2> Register an AirSynth account! </h2>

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
                Create an account here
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
      <h1> AirSynth </h1>
      
      <span className="current-note-left">{currentNote1}</span> {/* note 1 */}

      {/* Live video player inside this image tag! It listens to port 8000 which also needs to be running */}
      <div className="camera-feed">
         
        <img 
            src="http://localhost:8000/video_feed" 
            alt="Camera Stream" 
            width="640" 
            height="480"
        />

      </div>

      <span className="current-note-right">{currentNote2}</span> {/* note 2 */}
      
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

    </div>
  );
}

export default App
