import React from 'react';
import ChatWindow from '../components/ChatWindow';

export default function Assistant({ chat }) {
  return (
    <ChatWindow
      sessionId={chat.sessionId}
      messages={chat.messages}
      loading={chat.loading}
      onSendMessage={chat.sendMessage}
      onClearConversation={chat.clearConversation}
      onNewSession={chat.startNewSession}
    />
  );
}
