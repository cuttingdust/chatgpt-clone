import ChatShell from "../chat-shell";

interface Props {
  params: { id: string };
}

export default function ChatConversationPage({ params }: Props) {
  return <ChatShell conversationId={params.id} />;
}
