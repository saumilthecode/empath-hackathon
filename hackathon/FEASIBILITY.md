# EMpath feasibility evidence

The current MVP combines intentional Listen with a private, sensor-informed check-in and a wearer-controlled caregiver exchange. Either person can ask for clarification or offer a different way to continue. [Classroom demo](DEMO.md)

## What familiar tools already support

| Tool | What the current documentation shows |
| --- | --- |
| Apple Messages on Mac | Participants compose and send text. An iMessage inline reply can refer to a specific earlier message. Direct replies already handle much of the context a manual quote carries. [Send a message](https://support.apple.com/guide/messages/send-messages-icht35827/mac) · [Send an inline reply](https://support.apple.com/guide/messages/send-an-inline-reply-icht4a6d29fb/14.0/mac/15.0) |
| Apple Live Speech | A person can type or choose a saved phrase and then select Speak. This gives them control over when to voice the text in a supported situation. [Apple Live Speech](https://support.apple.com/en-au/105018) |
| TD Snap | Core First supports symbols and the Text page set supports text. The Message Window lets people compose and speak a message. QuickFires include a Repairs category. The manual also documents touch, switch scanning and eye gaze. [Page sets and access methods](https://www.tobiidynavox.com/pages/td-snap) · [Message Window, p. 23](https://download.mytobiidynavox.com/Snap/documents/TD_Snap_UsersManual_en-US.pdf#page=23) · [QuickFires, p. 28](https://download.mytobiidynavox.com/Snap/documents/TD_Snap_UsersManual_en-US.pdf#page=28) · [Access Method, pp. 112–113](https://download.mytobiidynavox.com/Snap/documents/TD_Snap_UsersManual_en-US.pdf#page=112) |
| COMPA | In remote meetings, the research prototype combines live captions, contextual phrase starters and a partner view. Its authors studied five conversations that each included an AAC user and a partner. EMpath is testing a local classroom workflow with a private invitation and feedback after an accommodation. [COMPA study, CHI 2024](https://www.cs.cmu.edu/~jbigham/pubs/pdfs/2024/compa.pdf) |

The external product descriptions reflect documentation checked on 28 November 2026. The table describes individual functions people may already use.

## What the prototype supports

| Setup | Available workflow |
| --- | --- |
| Paired BOX-3 and Mac | The wearer records a Listen clip and can use the transcript, tentative tone or suggested question. A sustained change in live signals can offer a private check-in. Quick Words speaks a chosen phrase, and a separate confirmation shares it to the caregiver view. |
| Browser fallback | The wearer opens Quick Words directly or starts a manual check-in. A confirmed share, caregiver reply and wearer feedback work in separate windows even in communication-only mode. The full browser app also has a separate live-caption pipeline. |
| Offline paper fallback | The wearer can point to the same eight choices during an interruption. [Paper choice board](emexpress-paper-board.pdf) |

Run the same exchange with and without the paired BOX-3 to compare the steps the hardware changes. The automated checks exercise the browser exchange and consent boundaries. The hands-on results cover USB, speaker playback, microphone capture and live G9 on the bench. Mounted fit and participant usefulness remain open. [Verification record](EVIDENCE.md) · [Comparison plan](EVALUATION.md)

The turtle and Mac are the implemented devices. Smartphones, smartwatches, other assistive toys and dedicated AAC devices are candidate interfaces for the same transcriber, choice and session logic. The [stage handoff](SUTD-HANDOFF.md) lists the current setup and recovery steps.

## Off-script wording

The fixed synthetic rehearsal exercises inputs outside the stage script. It passed 19 of 19 required cases, including five complete clarification exchanges, seven read-only reviews, four expression drafts and three invalid-input checks. On three harder exploratory phrases, it kept the original wording and offered no suggested reply. These checks cover behavior on this set. [Rehearsal cases and command](../empath/rehearse_language.py)

## What participant testing would answer

Ask autistic participants and their communication partners to compare the workflow with their preferred tools. Record whether both people reached the intended meaning, which turns asked for clarification, and the effort each person reported. Let participants choose input and output methods, keep audio optional, and review the results with them.
