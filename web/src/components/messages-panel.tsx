/// docs/web/components/messages-panel.md
import { titleOf } from "../workflow";
import { useAppState, useController } from "../store-react";
import "../data/data.css";

const NO_MESSAGES = "Run the workflow to see its messages here.";

export function MessagesPanel() {
  const controller = useController();
  const messages = useAppState((state) => state.messages);
  const workflow = useAppState((state) => state.doc.workflow);
  const tools = useAppState((state) => state.tools);
  if (messages.length === 0) {
    return (
      <div className="grid-notice">
        <p>{NO_MESSAGES}</p>
      </div>
    );
  }
  return (
    <ul className="messages" aria-label="Messages">
      {messages.map((message, index) => {
        const node = message.node === null ? undefined : workflow.nodes.find((candidate) => candidate.id === message.node);
        return (
          <li key={index} className={"message " + message.level}>
            <span className="message-dot" role="img" aria-label={message.level} />
            <button type="button" className="message-node" disabled={node === undefined} onClick={() => node && controller.reveal(node.id)}>
              {node ? titleOf(node, tools.get(node.tool)) : ""}
            </button>
            <span className="message-text">{message.text}</span>
          </li>
        );
      })}
    </ul>
  );
}
