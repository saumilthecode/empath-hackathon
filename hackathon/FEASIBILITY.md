# EMpath feasibility evidence

Both the plain-text baseline and EMpath completed the same scripted exchange. In EMpath, the participant saw the original beside an editable question, shared the edited words with a link to the original, and acknowledged the partner’s answer on that message. A plain-text conversation also worked when the participant quoted and composed these turns manually.

## What familiar tools already support

| Tool | What the current documentation shows |
| --- | --- |
| Apple Messages on Mac | Participants compose and send text. An iMessage inline reply can refer to a specific earlier message. Direct replies already handle much of the context a manual quote carries. [Send a message](https://support.apple.com/guide/messages/send-messages-icht35827/mac) · [Send an inline reply](https://support.apple.com/guide/messages/send-an-inline-reply-icht4a6d29fb/14.0/mac/15.0) |
| Apple Live Speech | A person can type or choose a saved phrase and then select Speak. This gives them control over when to voice the text in a supported situation. [Apple Live Speech](https://support.apple.com/en-au/105018) |
| TD Snap | Core First supports symbols and the Text page set supports text. The Message Window lets people compose and speak a message. QuickFires include a Repairs category. The manual also documents touch, switch scanning and eye gaze. [Page sets and access methods](https://www.tobiidynavox.com/pages/td-snap) · [Message Window, p. 23](https://download.mytobiidynavox.com/Snap/documents/TD_Snap_UsersManual_en-US.pdf#page=23) · [QuickFires, p. 28](https://download.mytobiidynavox.com/Snap/documents/TD_Snap_UsersManual_en-US.pdf#page=28) · [Access Method, pp. 112–113](https://download.mytobiidynavox.com/Snap/documents/TD_Snap_UsersManual_en-US.pdf#page=112) |
| COMPA | In remote meetings, the research prototype combines live captions, contextual phrase starters and a partner view. Its authors studied five conversations that each included an AAC user and a partner. EMpath is testing a local classroom workflow with a private invitation and feedback after an accommodation. [COMPA study, CHI 2024](https://www.cs.cmu.edu/~jbigham/pubs/pdfs/2024/compa.pdf) |

Public documentation was checked on 28 November 2026. The hands-on test below used the same browser and session code for both workflows so it could isolate what the assistance changes. Apple and TD Snap features above are documentation checks. People can keep using the communication tools they already prefer.

## Repeat the comparison

Use two independent browser views in one room for each run. Use the [runbook](CONVERSATION.md) to open them. Text and symbols are enough. Start a fresh room between workflows.

1. In the partner view, type `Let's wrap up soon.`, choose **Use my words**, then **Share**. In the participant view, check the exact incoming words.
2. **Plain text.** In **Help me say it**, copy the original into a quote and add `How soon?`. Choose **Use my words** and edit that question to `How many minutes do I have?`. Check that the partner has seen neither question before **Share**. Share the draft with the quote. If reproducing this in a chat with inline replies, its Reply action can carry the original instead of a manually pasted quote.
3. **EMpath.** On the same original in a fresh room, choose **Make this clearer** and **Suggest a question**. Read the exact original beside the suggestion, `Should I stop now, or is there time to finish this part?`. Edit it to `How many minutes do I have?`. Check the partner view before **Share**. Share and check the linked quote in the partner view.
4. In each run, the partner types and shares `You have two minutes.`. In the plain-text run, the participant quotes that answer, types `I got it.`, reviews it, and shares the acknowledgement. In the assisted run, choose **I got it** on the answer. Read the acknowledgement in the partner view.

## Observed

| Check | Plain-text workflow | EMpath workflow |
| --- | --- | --- |
| Where the question came from | The participant supplied and edited the question. | The participant edited the suggested wording. The partner still supplied the answer. |
| How the original travelled | The quote was included in the text of the question. | The exact source appeared in private review and travelled with the shared question as a linked quote. |
| Before sharing | The edited question stayed in the participant’s view. | The edited question stayed in the participant’s view. |
| What confirmed the answer | The partner received a separate message containing the quoted answer and the typed acknowledgement. | The partner saw a confirmation on the exact answer. |
| Sends after the opening line | Three sends of authored text. | Two sends of authored text and one dedicated confirmation. |

Both runs passed in isolated Chrome contexts with the project’s browser UI, language helper and session logic. The test routed fixtures and local code in-process, without a running web listener, active room access or actual external requests. Both runs had zero unexpected requests and browser script errors. The send count describes these two scripts. It measures neither the time nor effort a person would need, and many messaging apps already support inline replies or reactions.

The plain-text route needs no suggestion and lets people write exactly what they want from the start. EMpath supplies a starting question, links the source and attaches the acknowledgement to its message. Reviewing suggestions takes time, and the proposed words can miss what matters. The participant decides what to send and the partner supplies the meaning. Two scripted runs cannot establish preference, lower effort, or better communication outcomes.

## Separate-device local pairing

The team ran the host on the Mac’s Wi-Fi IP and joined through the decoded QR in an isolated browser set to a 390-pixel viewport on the same Mac. The test checked link revocation and reuse, private editing, the linked quote, one response lost on purpose and retried without a duplicate, acknowledgement, refresh, and room end. One warm automated join took 48 ms on that Mac. A physical phone join and Wi-Fi performance in the venue remain unverified.

## Off-script wording

The fixed synthetic rehearsal exercises inputs outside the stage script. It passed 19 of 19 required cases, including five complete clarification exchanges, seven read-only reviews, four expression drafts and three invalid-input checks. On three harder exploratory phrases, it kept the original wording and offered no suggested reply. These checks cover behavior on this set. [Rehearsal cases and command](../empath/rehearse_language.py)

## What participant testing would answer

Ask autistic participants and their communication partners to compare the workflow with their preferred tools. Record whether both people reached the intended meaning, which turns asked for clarification, and the effort each person reported. Let participants choose input and output methods, keep audio optional, and review the results with them.
