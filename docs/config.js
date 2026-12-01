// Where the Viva API lives. Add ?api=https://... to the page address to point the site at another server.
window.VIVA_API = new URLSearchParams(location.search).get("api") || "https://viva-ai-interviewer-api.onrender.com";
