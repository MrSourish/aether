# JARVIS-inspired capabilities in Aether

Marvel’s films portray J.A.R.V.I.S. as Stark’s conversational assistant and the interface for his home, workshop, and suit. The useful patterns for Aether are quick conversations, a clear view of system state, personal context, and explicit controls for acting on a connected system. [Disney’s character overview](https://d23.com/wanda-maximoff-and-visions-mcu-origins-explained/) · [Imperial College London’s analysis](https://www.imperial.ac.uk/media/imperial-college/staff/education-development-unit/public/AI-Enhanced-Storytelling-24-mars-%281%29-%281%29.pdf)

| Capability | How Aether handles it |
| --- | --- |
| Hands-free interaction | Local wake detection, speaker matching, Whisper transcription when installed, and Windows speech playback. The command center can open the work, market, and lighting widgets using voice. |
| Personalization | The assistant name, reply voice, language, and startup workspace are saved per account. It keeps Personal and Business work items in separate queues. |
| Planning and business follow-up | Tasks, leads, due dates, waiting-for-reply status, and daily or weekly routines. The spoken work briefing reads the open and due items in the active workspace. |
| Biometric sign-in | WebAuthn passkeys through the device authenticator. Windows Hello face sign-in requires a compatible infrared camera. [Microsoft’s face authentication documentation](https://learn.microsoft.com/en-us/windows-hardware/design/device-experiences/windows-hello-face-authentication) |
| Connected gadgets | Home Assistant light states and explicit on/off controls for listed entities and a designated Aether account. [Home Assistant REST API](https://developers.home-assistant.io/docs/api/rest/) |
| Camera awareness | An optional MediaPipe pose estimator shows shoulder angle and raised hands locally in the camera preview. [MediaPipe Pose Landmarker](https://developers.google.com/edge/mediapipe/solutions/vision/pose_landmarker) |
| Market data | An account watchlist, imported historical closes, optional provider refresh, recent session change, and a 20-session average. [Alpha Vantage daily data documentation](https://www.alphavantage.co/documentation/) |
| Learning and maintenance | Sourced concepts, preset topic gap checks, freshness reviews, and due routines. Development Review stores a proposal, records its approval, tests a deterministic scaffold, and exports the result. GitHub Manager publishes an approved draft PR from an existing remote branch when configured. |

The app needs an open browser for hands-free interaction. Home Assistant support currently covers lights. Camera tracking reports visible landmarks, and the market watch uses historical data. Development Review tests a standalone scaffold. Publishing a draft pull request requires a configured GitHub repository and an existing remote branch. The operational features above use structured data, application code, and specialized local models.
