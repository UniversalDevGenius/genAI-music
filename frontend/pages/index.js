import { useState, useEffect } from 'react';
import Head from 'next/head';

export default function Home() {
  const [isAuthenticated, setIsAuthenticated] = useState(false);
  const [authToken, setAuthToken] = useState(null);
  const [currentUser, setCurrentUser] = useState(null);
  const [email, setEmail] = useState('');
  const [verificationCode, setVerificationCode] = useState('');
  const [showVerificationForm, setShowVerificationForm] = useState(false);
  const [prompt, setPrompt] = useState('');
  const [duration, setDuration] = useState(30.0);
  // Removed unused state variables: bpm, style, language
  const [isGenerating, setIsGenerating] = useState(false);
  const [generationProgress, setGenerationProgress] = useState(0);
  const [generatedTrack, setGeneratedTrack] = useState(null);
  const [playingClipId, setPlayingClipId] = useState(null);
  const [error, setError] = useState('');
  const [success, setSuccess] = useState('');
  const [userStatus, setUserStatus] = useState(null);
  const [showMusicForm, setShowMusicForm] = useState(false);

  const API_URL = process.env.NEXT_PUBLIC_API_URL || 'http://localhost:8000';

  useEffect(() => {
    // Check for existing token
    const token = localStorage.getItem('authToken');
    if (token) {
      setAuthToken(token);
      setIsAuthenticated(true);
      fetchUserInfo(token);
    }
  }, []);

  // Progress simulation during generation
  useEffect(() => {
    let interval;
    if (isGenerating) {
      setGenerationProgress(0);
      interval = setInterval(() => {
        setGenerationProgress(prev => {
          if (prev >= 90) return prev; // Stop at 90% until real completion
          return prev + Math.random() * 15;
        });
      }, 1000);
    } else {
      setGenerationProgress(0);
    }
    return () => clearInterval(interval);
  }, [isGenerating]);

  const requestEmailVerification = async () => {
    try {
      setError('');
      setSuccess('');
      
      const response = await fetch(`${API_URL}/auth/verify-email`, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
        },
        body: JSON.stringify({ email }),
      });

      if (response.ok) {
        const data = await response.json();
        setSuccess(`Verification code sent to ${email}. Code: ${data.verification_code}`);
        setShowVerificationForm(true);
      } else {
        const errorData = await response.json();
        setError('Failed to send verification code: ' + (errorData.detail || 'Unknown error'));
      }
    } catch (err) {
      setError('Failed to send verification code: ' + err.message);
    }
  };

  const verifyEmailCode = async () => {
    try {
      setError('');
      setSuccess('');
      
      const response = await fetch(`${API_URL}/auth/verify-code`, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
        },
        body: JSON.stringify({
          email,
          verification_code: verificationCode,
        }),
      });

      if (response.ok) {
        const data = await response.json();
        setAuthToken(data.access_token);
        setCurrentUser(data.user_info);
        setIsAuthenticated(true);
        localStorage.setItem('authToken', data.access_token);
        setSuccess('Email verified successfully! You can now generate music.');
        setShowVerificationForm(false);
        setVerificationCode('');
        await fetchUserStatus(email);
      } else {
        const errorData = await response.json();
        setError('Verification failed: ' + (errorData.detail || 'Unknown error'));
      }
    } catch (err) {
      setError('Verification failed: ' + err.message);
    }
  };

  const loginWithEmail = async () => {
    try {
      setError('');
      setSuccess('');
      
      const response = await fetch(`${API_URL}/auth/login`, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
        },
        body: JSON.stringify({ email }),
      });

      if (response.ok) {
        const data = await response.json();
        setAuthToken(data.access_token);
        setCurrentUser(data.user_info);
        setIsAuthenticated(true);
        localStorage.setItem('authToken', data.access_token);
        setSuccess('Login successful! You can now generate music.');
        await fetchUserStatus(email);
      } else {
        const errorData = await response.json();
        setError('Login failed: ' + (errorData.detail || 'Unknown error'));
      }
    } catch (err) {
      setError('Login failed: ' + err.message);
    }
  };

  const fetchUserInfo = async (token) => {
    try {
      const response = await fetch(`${API_URL}/auth/me`, {
        headers: {
          'Authorization': `Bearer ${token}`,
        },
      });

      if (response.ok) {
        const userData = await response.json();
        setCurrentUser(userData);
        setEmail(userData.email);
        await fetchUserStatus(userData.email);
      }
    } catch (err) {
      console.error('Failed to fetch user info:', err);
    }
  };

  const fetchUserStatus = async (userEmail) => {
    try {
      const response = await fetch(`${API_URL}/auth/user-status/${userEmail}`);
      if (response.ok) {
        const status = await response.json();
        setUserStatus(status);
      }
    } catch (err) {
      console.error('Failed to fetch user status:', err);
    }
  };

  const generateMusic = async () => {
    try {
      setIsGenerating(true);
      setError('');
      setSuccess('');
      setGenerationProgress(0);

      const response = await fetch(`${API_URL}/generate`, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
          'Authorization': `Bearer ${authToken}`,
        },
        body: JSON.stringify({
          prompt,
          duration,
        }),
      });

      if (response.ok) {
        const data = await response.json();
        setGenerationProgress(100);
        setGeneratedTrack(data);
        setSuccess('Music generated successfully! You can play and download your clips below.');
        setPrompt('');
        setDuration(30.0);
        setShowMusicForm(false);
        await fetchUserStatus(email);
      } else {
        const errorData = await response.json();
        setError('Generation failed: ' + (errorData.detail || 'Unknown error'));
      }
    } catch (err) {
      setError('Generation failed: ' + err.message);
    } finally {
      setIsGenerating(false);
      setTimeout(() => setGenerationProgress(0), 2000);
    }
  };

  const playClip = (clipId, audioUrl) => {
    try {
      // Stop currently playing audio if any
      if (playingClipId) {
        const currentAudio = document.getElementById(`audio-${playingClipId}`);
        if (currentAudio) {
          currentAudio.pause();
          currentAudio.currentTime = 0;
        }
      }

      // If clicking the same clip that's playing, stop it
      if (playingClipId === clipId) {
        setPlayingClipId(null);
        return;
      }

      // Start playing new clip
      const audio = document.getElementById(`audio-${clipId}`);
      if (audio) {
        audio.play();
        setPlayingClipId(clipId);
        
        // Reset playing state when audio ends
        audio.onended = () => {
          setPlayingClipId(null);
        };
      }
    } catch (err) {
      setError('Failed to play audio: ' + err.message);
    }
  };

  const logout = () => {
    setAuthToken(null);
    setCurrentUser(null);
    setIsAuthenticated(false);
    setEmail('');
    setVerificationCode('');
    setShowVerificationForm(false);
    setUserStatus(null);
    setGeneratedTrack(null);
    setShowMusicForm(false);
    setError('');
    setSuccess('');
    localStorage.removeItem('authToken');
  };

  const formatTimeRemaining = (nextGenerationTime) => {
    if (!nextGenerationTime) return '';
    
    const next = new Date(nextGenerationTime);
    const now = new Date();
    const diff = next - now;
    
    if (diff <= 0) return 'Ready to generate!';
    
    const hours = Math.floor(diff / (1000 * 60 * 60));
    const minutes = Math.floor((diff % (1000 * 60 * 60)) / (1000 * 60));
    
    return `${hours}h ${minutes}m remaining`;
  };

  return (
    <>
      <Head>
        <title>Make your music - AI Music Generator</title>
        <meta name="description" content="Create any song. Just imagine it." />
        <meta name="viewport" content="width=device-width, initial-scale=1" />
      </Head>

      <div className="app">
        {!isAuthenticated ? (
          <div className="landing-page">
            <div className="hero-section">
              <h1 className="hero-title">Make your music</h1>
              <p className="hero-subtitle">Create any song. Just imagine it.</p>
              
              <div className="auth-form">
                <input
                  type="email"
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                  placeholder="Enter your email address"
                  className="email-input"
                />
                
                {!showVerificationForm ? (
                  <div className="auth-buttons">
                    <button
                      onClick={requestEmailVerification}
                      disabled={!email}
                      className="btn-primary"
                    >
                      ♫ Start Creating
                    </button>
                    <button
                      onClick={loginWithEmail}
                      disabled={!email}
                      className="btn-secondary"
                    >
                      Already verified? Login
                    </button>
                  </div>
                ) : (
                  <div className="verification-form">
                    <input
                      type="text"
                      value={verificationCode}
                      onChange={(e) => setVerificationCode(e.target.value)}
                      placeholder="Enter 6-digit verification code"
                      className="verification-input"
                    />
                    <button
                      onClick={verifyEmailCode}
                      disabled={!verificationCode}
                      className="btn-primary"
                    >
                      Verify Code
                    </button>
                  </div>
                )}
              </div>

              <div className="features-grid">
                <div className="feature-card">
                  <div className="feature-icon">📝</div>
                  <div className="feature-text">Text to Music</div>
                </div>
                <div className="feature-card">
                  <div className="feature-icon">🎵</div>
                  <div className="feature-text">AI Generation</div>
                </div>
                <div className="feature-card">
                  <div className="feature-icon">⏱️</div>
                  <div className="feature-text">Duration Control</div>
                </div>
                <div className="feature-card">
                  <div className="feature-icon">🎧</div>
                  <div className="feature-text">Stream & Download</div>
                </div>
              </div>
            </div>

            {/* Track preview cards removed for cleaner interface */}
          </div>
        ) : (
          <div className="dashboard">
            <header className="dashboard-header">
              <div className="user-info">
                <h2>Welcome back! 🎵</h2>
                <p className="user-email">{email}</p>
                {userStatus && (
                  <p className="generation-status">
                    {userStatus.can_generate 
                      ? '✅ Ready to create music' 
                      : `⏳ ${formatTimeRemaining(userStatus.next_generation_time)}`
                    }
                  </p>
                )}
              </div>
              <button onClick={logout} className="logout-btn">
                Logout
              </button>
            </header>

            {userStatus && !userStatus.can_generate && (
              <div className="cooldown-notice">
                <div className="cooldown-content">
                  <h3>⏰ 24-Hour Cooldown Active</h3>
                  <p>Please wait between music generations to ensure quality and fair usage.</p>
                  {userStatus.next_generation_time && (
                    <div className="next-generation">
                      Next generation available: {formatTimeRemaining(userStatus.next_generation_time)}
                    </div>
                  )}
                </div>
              </div>
            )}

            {!showMusicForm && !isGenerating && !generatedTrack && (
              <div className="create-section">
                <h1 className="create-title">Make your music</h1>
                <p className="create-subtitle">Create any song. Just imagine it.</p>
                
                <button
                  onClick={() => setShowMusicForm(true)}
                  disabled={!userStatus?.can_generate}
                  className="start-creating-btn"
                >
                  ♫ Start Creating
                </button>
              </div>
            )}

            {showMusicForm && !isGenerating && (
              <div className="music-form">
                <div className="form-header">
                  <h2>Describe your music</h2>
                  <button 
                    onClick={() => setShowMusicForm(false)}
                    className="close-btn"
                  >
                    ✕
                  </button>
                </div>

                <div className="form-content">
                  <div className="input-group">
                    <label>Music Description *</label>
                    <textarea
                      value={prompt}
                      onChange={(e) => setPrompt(e.target.value)}
                      placeholder="Describe the music you want to create... (e.g., 'A peaceful piano melody with soft strings and gentle rain sounds')"
                      className="prompt-input"
                      rows={4}
                    />
                  </div>

                  <div className="input-group">
                    <label>Duration (seconds)</label>
                    <input
                      type="number"
                      min={10}
                      max={300}
                      value={duration}
                      onChange={(e) => setDuration(parseFloat(e.target.value))}
                      className="number-input"
                    />
                  </div>

                  <button
                    onClick={generateMusic}
                    disabled={!prompt.trim() || !userStatus?.can_generate}
                    className="generate-btn"
                  >
                    🎵 Generate Music
                  </button>
                </div>
              </div>
            )}

            {isGenerating && (
              <div className="generation-progress">
                <div className="progress-content">
                  <h2>Creating your music...</h2>
                  <p>Our AI is composing your unique track</p>
                  
                  <div className="progress-bar">
                    <div 
                      className="progress-fill"
                      style={{ width: `${generationProgress}%` }}
                    ></div>
                  </div>
                  
                  <div className="progress-text">
                    {generationProgress.toFixed(0)}% Complete
                  </div>

                  <div className="progress-steps">
                    <div className={`step ${generationProgress > 20 ? 'active' : ''}`}>
                      🎼 Composing melody
                    </div>
                    <div className={`step ${generationProgress > 50 ? 'active' : ''}`}>
                      🎹 Adding instruments
                    </div>
                    <div className={`step ${generationProgress > 80 ? 'active' : ''}`}>
                      🎚️ Mixing & mastering
                    </div>
                  </div>
                </div>
              </div>
            )}

            {generatedTrack && (
              <div className="result-section">
                <div className="result-header">
                  <h2>🎵 Your music is ready!</h2>
                  <button 
                    onClick={() => {
                      setGeneratedTrack(null);
                      setShowMusicForm(true);
                    }}
                    className="create-another-btn"
                  >
                    Create Another
                  </button>
                </div>

                {generatedTrack.clips && generatedTrack.clips.length > 0 && (
                  <div className="clips-grid">
                    {generatedTrack.clips.map((clip, index) => (
                      <div key={clip.clip_id || index} className="clip-card">
                        <div className="clip-header">
                          <h3>{clip.title || `Variation ${index + 1}`}</h3>
                          {clip.duration && <span className="clip-duration">{clip.duration}s</span>}
                        </div>
                        
                        {clip.tags && (
                          <div className="clip-tags">{clip.tags}</div>
                        )}

                        <div className="clip-waveform">
                          <div className="waveform-bars">
                            {Array.from({length: 20}).map((_, i) => (
                              <div 
                                key={i} 
                                className={`bar ${playingClipId === clip.clip_id ? 'playing' : ''}`}
                                style={{ 
                                  height: `${Math.random() * 40 + 20}px`,
                                  animationDelay: `${i * 0.1}s`
                                }}
                              ></div>
                            ))}
                          </div>
                        </div>

                        <audio
                          id={`audio-${clip.clip_id}`}
                          preload="none"
                          style={{ display: 'none' }}
                        >
                          <source src={clip.audio_url} type="audio/mpeg" />
                        </audio>
                        
                        <div className="clip-controls">
                          <button
                            onClick={() => playClip(clip.clip_id, clip.audio_url)}
                            className={`play-btn ${playingClipId === clip.clip_id ? 'playing' : ''}`}
                          >
                            {playingClipId === clip.clip_id ? '⏸️' : '▶️'}
                          </button>
                          
                          <a
                            href={clip.audio_url}
                            download={`${clip.title || `clip_${index + 1}`}.mp3`}
                            className="download-btn"
                          >
                            💾 Download
                          </a>
                        </div>
                      </div>
                    ))}
                  </div>
                )}
              </div>
            )}
          </div>
        )}

        {error && (
          <div className="notification error">
            <span className="notification-icon">❌</span>
            {error}
            <button onClick={() => setError('')} className="notification-close">✕</button>
          </div>
        )}

        {success && (
          <div className="notification success">
            <span className="notification-icon">✅</span>
            {success}
            <button onClick={() => setSuccess('')} className="notification-close">✕</button>
          </div>
        )}
      </div>

      <style jsx global>{`
        * {
          margin: 0;
          padding: 0;
          box-sizing: border-box;
        }
        
        body {
          font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', 'Roboto', sans-serif;
          background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
          min-height: 100vh;
          color: white;
          overflow-x: hidden;
        }

        .app {
          min-height: 100vh;
          position: relative;
        }

        /* Landing Page Styles */
        .landing-page {
          display: flex;
          flex-direction: column;
          align-items: center;
          justify-content: center;
          min-height: 100vh;
          padding: 20px;
          text-align: center;
          position: relative;
        }

        .hero-section {
          max-width: 600px;
          margin-bottom: 60px;
          z-index: 2;
          position: relative;
        }

        .hero-title {
          font-size: 4rem;
          font-weight: 700;
          margin-bottom: 1rem;
          background: linear-gradient(45deg, #ffffff, #e1e8ff);
          -webkit-background-clip: text;
          -webkit-text-fill-color: transparent;
          background-clip: text;
        }

        .hero-subtitle {
          font-size: 1.5rem;
          margin-bottom: 3rem;
          opacity: 0.9;
          color: #d1d8ff;
        }

        .auth-form {
          background: rgba(255, 255, 255, 0.1);
          backdrop-filter: blur(20px);
          border: 1px solid rgba(255, 255, 255, 0.2);
          border-radius: 20px;
          padding: 2rem;
          margin-bottom: 3rem;
        }

        .email-input, .verification-input {
          width: 100%;
          padding: 1rem 1.5rem;
          border: none;
          border-radius: 50px;
          background: rgba(255, 255, 255, 0.15);
          color: white;
          font-size: 1rem;
          margin-bottom: 1.5rem;
          backdrop-filter: blur(10px);
          border: 1px solid rgba(255, 255, 255, 0.2);
        }

        .email-input::placeholder, .verification-input::placeholder {
          color: rgba(255, 255, 255, 0.7);
        }

        .email-input:focus, .verification-input:focus {
          outline: none;
          border: 1px solid rgba(255, 255, 255, 0.4);
          box-shadow: 0 0 20px rgba(255, 255, 255, 0.1);
        }

        .auth-buttons {
          display: flex;
          flex-direction: column;
          gap: 1rem;
        }

        .btn-primary {
          background: linear-gradient(135deg, #ff6b9d, #c44569);
          border: none;
          padding: 1rem 2rem;
          border-radius: 50px;
          color: white;
          font-size: 1.1rem;
          font-weight: 600;
          cursor: pointer;
          transition: all 0.3s ease;
        }

        .btn-primary:hover:not(:disabled) {
          transform: translateY(-2px);
          box-shadow: 0 10px 30px rgba(255, 107, 157, 0.4);
        }

        .btn-primary:disabled {
          opacity: 0.5;
          cursor: not-allowed;
        }

        .btn-secondary {
          background: transparent;
          border: 2px solid rgba(255, 255, 255, 0.3);
          padding: 1rem 2rem;
          border-radius: 50px;
          color: white;
          font-size: 1rem;
          cursor: pointer;
          transition: all 0.3s ease;
        }

        .btn-secondary:hover:not(:disabled) {
          background: rgba(255, 255, 255, 0.1);
          border-color: rgba(255, 255, 255, 0.5);
        }

        .features-grid {
          display: grid;
          grid-template-columns: repeat(2, 1fr);
          gap: 1.5rem;
          max-width: 500px;
          margin: 0 auto;
        }

        .feature-card {
          background: rgba(255, 255, 255, 0.1);
          backdrop-filter: blur(10px);
          border: 1px solid rgba(255, 255, 255, 0.2);
          border-radius: 15px;
          padding: 1.5rem;
          text-align: center;
          transition: all 0.3s ease;
          min-height: 120px;
          display: flex;
          flex-direction: column;
          justify-content: center;
          align-items: center;
        }

        .feature-card:hover {
          transform: translateY(-5px);
          background: rgba(255, 255, 255, 0.15);
        }

        .feature-icon {
          font-size: 2rem;
          margin-bottom: 0.5rem;
        }

        .feature-text {
          font-size: 0.9rem;
          opacity: 0.9;
        }

        /* Track card styles removed for cleaner interface */

        /* Dashboard Styles */
        .dashboard {
          max-width: 1200px;
          margin: 0 auto;
          padding: 20px;
          min-height: 100vh;
        }

        .dashboard-header {
          display: flex;
          justify-content: space-between;
          align-items: center;
          margin-bottom: 2rem;
          background: rgba(255, 255, 255, 0.1);
          backdrop-filter: blur(20px);
          border: 1px solid rgba(255, 255, 255, 0.2);
          border-radius: 20px;
          padding: 1.5rem;
        }

        .user-info h2 {
          font-size: 1.5rem;
          margin-bottom: 0.5rem;
        }

        .user-email {
          opacity: 0.8;
          margin-bottom: 0.5rem;
        }

        .generation-status {
          font-size: 0.9rem;
          opacity: 0.9;
        }

        .logout-btn {
          background: rgba(255, 255, 255, 0.2);
          border: 1px solid rgba(255, 255, 255, 0.3);
          color: white;
          padding: 0.75rem 1.5rem;
          border-radius: 10px;
          cursor: pointer;
          transition: all 0.3s ease;
        }

        .logout-btn:hover {
          background: rgba(255, 255, 255, 0.3);
        }

        .cooldown-notice {
          background: rgba(255, 193, 7, 0.1);
          border: 1px solid rgba(255, 193, 7, 0.3);
          border-radius: 15px;
          padding: 1.5rem;
          margin-bottom: 2rem;
          text-align: center;
        }

        .cooldown-content h3 {
          margin-bottom: 0.5rem;
          color: #ffc107;
        }

        .next-generation {
          margin-top: 1rem;
          font-weight: 600;
          color: #ffc107;
        }

        .create-section {
          text-align: center;
          margin: 4rem 0;
        }

        .create-title {
          font-size: 3rem;
          margin-bottom: 1rem;
          background: linear-gradient(45deg, #ffffff, #e1e8ff);
          -webkit-background-clip: text;
          -webkit-text-fill-color: transparent;
          background-clip: text;
        }

        .create-subtitle {
          font-size: 1.2rem;
          opacity: 0.9;
          margin-bottom: 2rem;
        }

        .start-creating-btn {
          background: linear-gradient(135deg, #ff6b9d, #c44569);
          border: none;
          padding: 1.2rem 3rem;
          border-radius: 50px;
          color: white;
          font-size: 1.2rem;
          font-weight: 600;
          cursor: pointer;
          transition: all 0.3s ease;
        }

        .start-creating-btn:hover:not(:disabled) {
          transform: translateY(-3px);
          box-shadow: 0 15px 40px rgba(255, 107, 157, 0.4);
        }

        .start-creating-btn:disabled {
          opacity: 0.5;
          cursor: not-allowed;
        }

        .music-form {
          background: rgba(255, 255, 255, 0.1);
          backdrop-filter: blur(20px);
          border: 1px solid rgba(255, 255, 255, 0.2);
          border-radius: 20px;
          padding: 2rem;
          max-width: 600px;
          margin: 2rem auto;
        }

        .form-header {
          display: flex;
          justify-content: space-between;
          align-items: center;
          margin-bottom: 2rem;
        }

        .form-header h2 {
          font-size: 1.5rem;
        }

        .close-btn {
          background: none;
          border: none;
          color: white;
          font-size: 1.5rem;
          cursor: pointer;
          opacity: 0.7;
          transition: opacity 0.3s ease;
        }

        .close-btn:hover {
          opacity: 1;
        }

        .form-content {
          display: flex;
          flex-direction: column;
          gap: 1.5rem;
        }

        /* Removed form-row styles - no longer needed */

        .input-group {
          display: flex;
          flex-direction: column;
          gap: 0.5rem;
        }

        .input-group label {
          font-weight: 600;
          opacity: 0.9;
        }

        .prompt-input, .number-input {
          background: rgba(255, 255, 255, 0.1);
          border: 1px solid rgba(255, 255, 255, 0.2);
          border-radius: 10px;
          padding: 1rem;
          color: white;
          font-size: 1rem;
        }

        .prompt-input {
          resize: vertical;
          min-height: 100px;
        }

        .prompt-input::placeholder, .number-input::placeholder {
          color: rgba(255, 255, 255, 0.6);
        }

        .prompt-input:focus, .number-input:focus {
          outline: none;
          border-color: rgba(255, 255, 255, 0.4);
          background: rgba(255, 255, 255, 0.15);
        }

        .generate-btn {
          background: linear-gradient(135deg, #667eea, #764ba2);
          border: none;
          padding: 1rem 2rem;
          border-radius: 15px;
          color: white;
          font-size: 1.1rem;
          font-weight: 600;
          cursor: pointer;
          transition: all 0.3s ease;
          margin-top: 1rem;
        }

        .generate-btn:hover:not(:disabled) {
          transform: translateY(-2px);
          box-shadow: 0 10px 30px rgba(102, 126, 234, 0.4);
        }

        .generate-btn:disabled {
          opacity: 0.5;
          cursor: not-allowed;
        }

        .generation-progress {
          text-align: center;
          padding: 3rem;
          max-width: 500px;
          margin: 2rem auto;
          background: rgba(255, 255, 255, 0.1);
          backdrop-filter: blur(20px);
          border: 1px solid rgba(255, 255, 255, 0.2);
          border-radius: 20px;
        }

        .progress-content h2 {
          margin-bottom: 0.5rem;
          background: linear-gradient(45deg, #ffffff, #e1e8ff);
          -webkit-background-clip: text;
          -webkit-text-fill-color: transparent;
          background-clip: text;
        }

        .progress-content p {
          opacity: 0.8;
          margin-bottom: 2rem;
        }

        .progress-bar {
          width: 100%;
          height: 8px;
          background: rgba(255, 255, 255, 0.2);
          border-radius: 4px;
          margin: 2rem 0 1rem 0;
          overflow: hidden;
        }

        .progress-fill {
          height: 100%;
          background: linear-gradient(90deg, #ff6b9d, #667eea);
          border-radius: 4px;
          transition: width 0.5s ease;
        }

        .progress-text {
          font-weight: 600;
          margin-bottom: 2rem;
        }

        .progress-steps {
          display: flex;
          flex-direction: column;
          gap: 0.5rem;
          text-align: left;
        }

        .step {
          opacity: 0.5;
          transition: opacity 0.3s ease;
        }

        .step.active {
          opacity: 1;
          color: #ff6b9d;
        }

        .result-section {
          max-width: 800px;
          margin: 2rem auto;
        }

        .result-header {
          display: flex;
          justify-content: space-between;
          align-items: center;
          margin-bottom: 2rem;
          background: rgba(255, 255, 255, 0.1);
          backdrop-filter: blur(20px);
          border: 1px solid rgba(255, 255, 255, 0.2);
          border-radius: 20px;
          padding: 1.5rem;
        }

        .create-another-btn {
          background: linear-gradient(135deg, #28a745, #20c997);
          border: none;
          padding: 0.75rem 1.5rem;
          border-radius: 10px;
          color: white;
          cursor: pointer;
          transition: all 0.3s ease;
        }

        .create-another-btn:hover {
          transform: translateY(-2px);
          box-shadow: 0 10px 20px rgba(40, 167, 69, 0.3);
        }

        .clips-grid {
          display: grid;
          gap: 1.5rem;
          grid-template-columns: repeat(auto-fit, minmax(300px, 1fr));
        }

        .clip-card {
          background: rgba(255, 255, 255, 0.1);
          backdrop-filter: blur(20px);
          border: 1px solid rgba(255, 255, 255, 0.2);
          border-radius: 20px;
          padding: 1.5rem;
          transition: all 0.3s ease;
        }

        .clip-card:hover {
          transform: translateY(-5px);
          background: rgba(255, 255, 255, 0.15);
        }

        .clip-header {
          display: flex;
          justify-content: space-between;
          align-items: center;
          margin-bottom: 1rem;
        }

        .clip-header h3 {
          font-size: 1.1rem;
        }

        .clip-duration {
          opacity: 0.7;
          font-size: 0.9rem;
        }

        .clip-tags {
          font-size: 0.8rem;
          opacity: 0.7;
          margin-bottom: 1rem;
          background: rgba(255, 255, 255, 0.1);
          padding: 0.5rem;
          border-radius: 8px;
        }

        .clip-waveform {
          margin: 1rem 0;
          height: 60px;
          display: flex;
          align-items: center;
          justify-content: center;
        }

        .waveform-bars {
          display: flex;
          align-items: end;
          gap: 2px;
          height: 40px;
        }

        .bar {
          width: 3px;
          background: linear-gradient(to top, #667eea, #764ba2);
          border-radius: 1px;
          transition: all 0.3s ease;
        }

        .bar.playing {
          animation: wave 1s ease-in-out infinite alternate;
        }

        @keyframes wave {
          0% { transform: scaleY(0.5); }
          100% { transform: scaleY(1.2); }
        }

        .clip-controls {
          display: flex;
          gap: 1rem;
          align-items: center;
        }

        .play-btn {
          background: linear-gradient(135deg, #667eea, #764ba2);
          border: none;
          border-radius: 50%;
          width: 50px;
          height: 50px;
          color: white;
          font-size: 1.2rem;
          cursor: pointer;
          transition: all 0.3s ease;
        }

        .play-btn:hover {
          transform: scale(1.1);
          box-shadow: 0 5px 15px rgba(102, 126, 234, 0.4);
        }

        .play-btn.playing {
          background: linear-gradient(135deg, #dc3545, #c82333);
        }

        .download-btn {
          background: linear-gradient(135deg, #28a745, #20c997);
          color: white;
          text-decoration: none;
          padding: 0.5rem 1rem;
          border-radius: 8px;
          font-size: 0.9rem;
          transition: all 0.3s ease;
        }

        .download-btn:hover {
          transform: translateY(-2px);
          box-shadow: 0 5px 15px rgba(40, 167, 69, 0.3);
        }

        .notification {
          position: fixed;
          top: 20px;
          right: 20px;
          padding: 1rem 1.5rem;
          border-radius: 10px;
          color: white;
          display: flex;
          align-items: center;
          gap: 0.5rem;
          backdrop-filter: blur(10px);
          z-index: 1000;
          max-width: 400px;
          animation: slideIn 0.3s ease;
        }

        @keyframes slideIn {
          from { transform: translateX(100%); opacity: 0; }
          to { transform: translateX(0); opacity: 1; }
        }

        .notification.error {
          background: rgba(220, 53, 69, 0.9);
          border: 1px solid rgba(220, 53, 69, 0.3);
        }

        .notification.success {
          background: rgba(40, 167, 69, 0.9);
          border: 1px solid rgba(40, 167, 69, 0.3);
        }

        .notification-close {
          background: none;
          border: none;
          color: white;
          cursor: pointer;
          opacity: 0.7;
          margin-left: auto;
        }

        .notification-close:hover {
          opacity: 1;
        }

        @media (max-width: 768px) {
          .hero-title {
            font-size: 2.5rem;
          }
          
          .hero-subtitle {
            font-size: 1.2rem;
          }
          
          .features-grid {
            grid-template-columns: repeat(2, 1fr);
          }
          
          .preview-tracks {
            flex-direction: column;
            gap: 1rem;
            position: static;
            transform: none;
            margin-top: 2rem;
          }
          
          .track-card {
            width: 150px;
            height: 200px;
            margin: 0 auto;
          }
          
          .form-row {
            grid-template-columns: 1fr;
          }
          
          .dashboard-header {
            flex-direction: column;
            gap: 1rem;
            text-align: center;
          }
          
          .result-header {
            flex-direction: column;
            gap: 1rem;
            text-align: center;
          }
          
          .clips-grid {
            grid-template-columns: 1fr;
          }
        }
      `}</style>
    </>
  );
}