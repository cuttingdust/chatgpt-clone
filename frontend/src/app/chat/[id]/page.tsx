import ChatShell from "../chat-shell";

interface Props {
  params: Promise<{ id: string }>;
}

export default async function ChatConversationPage({ params }: Props) {
  const { id } = await params;
  return <ChatShell conversationId={id} />;
}
