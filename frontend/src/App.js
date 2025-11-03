// frontend/src/App.js
import React, { useState, useRef, useEffect, useCallback } from 'react';
import ReactMarkdown from 'react-markdown';
import './App.css';
import Cubes from './Cubes';
import SendIcon from './SendIcon';

function App() {
  const [messages, setMessages] = useState([]);
  const [input, setInput] = useState('');
  const [pdfUploaded, setPdfUploaded] = useState(false); 
  
  const chatWindowRef = useRef(null);
  const textAreaRef = useRef(null);
  const fileInputRef = useRef(null);
  const backendUrl = 'http://127.0.0.1:8000';

  const isChatStarted = messages.length > 0;

  useEffect(() => {
    if (chatWindowRef.current) {
      chatWindowRef.current.scrollTop = chatWindowRef.current.scrollHeight;
    }
  }, [messages]);
  
  useEffect(() => {
    if (textAreaRef.current) {
      textAreaRef.current.style.height = 'auto';
      textAreaRef.current.style.height = `${textAreaRef.current.scrollHeight}px`;
    }
  }, [input]);

  const handleFileUpload = useCallback(async (file) => {
    if (!file) return;
    const formData = new FormData();
    formData.append('file', file);
    try {
      setMessages(prev => [...prev, { role: 'assistant', content: `Uploading '${file.name}'...`, type: 'text' }]);
      const response = await fetch(`${backendUrl}/api/upload_pdf`, { method: 'POST', body: formData });
      if (!response.ok) throw new Error("File upload failed");
      const data = await response.json();
      setPdfUploaded(true);
      setMessages(prev => [...prev, { role: 'assistant', content: data.message, type: 'text' }]);
    } catch (error) {
      setMessages(prev => [...prev, { role: 'assistant', content: `Sorry, file upload failed: ${error.message}`, type: 'text' }]);
    }
  }, []);

  const handleFileChange = (event) => {
    const file = event.target.files[0];
    if (file) {
      handleFileUpload(file);
    }
    event.target.value = null; 
  };
  
  const handleSend = async (messageText = input) => {
    if (!messageText.trim()) return;

    const userMessage = { role: 'user', content: messageText, type: 'text' };
    const currentMessages = [...messages, userMessage];
    setMessages(currentMessages);
    if(messageText === input) setInput('');

    try {
      const response = await fetch(`${backendUrl}/api/chat`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ message: messageText, history: currentMessages, pdf_uploaded: pdfUploaded }),
      });
      if (!response.ok) throw new Error("API request failed");
      const data = await response.json();
      const assistantMessage = { role: 'assistant', content: data.answer, type: data.type };
      setMessages(prev => [...prev, assistantMessage]);
    } catch (error) {
      const errorMessage = { role: 'assistant', content: `Sorry, an error occurred: ${error.message}`, type: 'text' };
      setMessages(prev => [...prev, errorMessage]);
    }
  };

  const SuggestionChip = ({ text }) => (
    <button className="chip" onClick={() => handleSend(text)}>
      {text}
    </button>
  );
  
  const renderMessageContent = (msg) => {
    const content = String(msg.content || '');
    if (msg.type === 'image_path' && content.includes('.png')) {
      const imageUrl = `${backendUrl}/${content.replace(/\\/g, '/')}`;
      return <img src={imageUrl} alt="diagram" style={{ maxWidth: '100%', borderRadius: '10px' }} />;
    }
    return <ReactMarkdown>{content}</ReactMarkdown>;
  };

  return (
    <div className="App">
      {/* Pass showNova prop - hide NOVA when chat starts */}
      <Cubes 
        gridCols={16} 
        gridRows={9} 
        showNova={!isChatStarted}
      />
      
      {/* The chat-area now holds the background */}
      <div className={`chat-area ${isChatStarted ? 'active' : ''}`}>
        <div ref={chatWindowRef} className={`chat-window ${isChatStarted ? 'visible' : ''}`}>
          {isChatStarted ? messages.map((msg, index) => (
              <div key={index} className="message-wrapper">
                <div className={`message-icon ${msg.role}-icon`}>
                  {msg.role === 'user' ? 'You' : 'NOVA'}
                </div>
                <div className="message-content">
                  {renderMessageContent(msg)}
                </div>
              </div>
            )) : (
              <div className="welcome-screen">
                <h1>Happy Thursday, Vedant</h1>
                <p style={{marginTop: '1rem', fontSize: '1.1rem', opacity: '0.8'}}>Meet NOVA - Your AI Assistant</p>
              </div>
          )}
        </div>
      </div>
      
      <div className={`input-container ${isChatStarted ? 'docked' : ''}`}>
        {!isChatStarted && (
            <div className="suggestion-chips">
                <SuggestionChip text="Summarize this PDF" />
                <SuggestionChip text="Explain a code snippet" />
                <SuggestionChip text="Draw a flowchart" />
                <SuggestionChip text="Show employee salaries" />
            </div>
        )}

        <div className="input-area">
          <input type="file" accept=".pdf" onChange={handleFileChange} style={{display: 'none'}} ref={fileInputRef} />
          <button onClick={() => fileInputRef.current.click()} className="file-upload-btn">
            <img 
             src="https://img.icons8.com/?size=100&id=ap9jkLlwlM64&format=png&color=FFFFFF" 
             alt="Upload PDF"
            />
          </button>
          <textarea
            ref={textAreaRef}
            value={input}
            placeholder={isChatStarted ? "Reply to NOVA..." : "How can I help you today?"}
            className="input-textarea"
            rows={1}
            onChange={(e) => setInput(e.target.value)}
            onKeyPress={(e) => e.key === 'Enter' && !e.shiftKey && (e.preventDefault(), handleSend())}
          />
          <button onClick={() => handleSend()} className="send-btn">
            <SendIcon />
          </button>
        </div>
      </div>
    </div>
  );
}

export default App;