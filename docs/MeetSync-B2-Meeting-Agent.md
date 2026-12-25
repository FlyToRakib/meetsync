# **MeetSync B2 — AI Meeting Agent Plan**

**Status:** Later plan. Do not build this yet.\
**Depends on:** Live translation and meeting notes in [MeetSync.md](MeetSync.md).

## **1. Overview**

The meeting agent joins a client conversation and answers questions the way a trained team member would. It listens, finds the answer in an approved knowledge base and replies by voice in the client's language.

For example:

- Client: "Does your package include hosting and support?"
- The agent finds the answer in the approved service document.
- Agent: "Yes. The standard package includes hosting and three months of support."
- If the answer is not in the knowledge base: "I don't have confirmed information on that. I'll ask the team to follow up."

The unanswered question then appears in the meeting notes as an action item.

## **2. Principles**

| Principle          | Requirement                                                    |
| ------------------ | -------------------------------------------------------------- |
| Approved knowledge | Business answers come only from the knowledge base             |
| Honesty            | The agent says it is an AI at the start and whenever asked     |
| No guessing        | With no reliable source, it offers a follow-up                 |
| No commitments     | It cannot agree to prices, discounts, deadlines or contracts   |
| Human control      | A person can mute it or take over instantly                    |
| Local first        | Knowledge, conversation and AI processing stay on the computer |
| Traceable          | Every answer is logged with its sources                        |

## **3. Three levels of independence**

Build these in order. Each level must prove its accuracy before the next one starts.

| Level         | What it does                                                 | Who speaks           |
| ------------- | ------------------------------------------------------------ | -------------------- |
| 1. Assistant  | Privately shows suggested answers and sources to the user    | User                 |
| 2. Supervised | Prepares an answer and speaks it after the user approves     | Agent, with approval |
| 3. Autonomous | Holds the conversation itself, within its allowed topics     | Agent                |

Level 1 is useful on its own and carries the least risk, because the client never hears an unchecked answer.

## **4. What B2 reuses**

| From the current plan        | Use in B2                                   |
| ---------------------------- | ------------------------------------------- |
| Audio routing                | Hear the client and speak into the meeting  |
| Speech recognition           | Understand questions                        |
| Transcript event stream      | Trigger the agent when the client speaks    |
| Translation and voices       | Answer in the client's language             |
| LLM engine and adapters      | Write answers                               |
| Fact checker                 | Check answers against their sources         |
| Meeting notes                | Record answers, promises and follow-ups     |
| Custom dictionary            | Preserve product and company names          |

New parts: the knowledge base, conversation control, the answer policy and the agent interface.

## **5. How it works**

```plaintext
Client speaks
     │
Speech recognition ─► Has the client finished, and is an answer needed?
                                      │
                         Search the approved knowledge base
                                      │
                         Reliable source found?
                            │                 │
                           Yes                No
                            │                 │
                      Write answer      Offer a follow-up
                            │                 │
                      Check policy ───────────┤
                                              │
                    Show (level 1) · Approve (level 2) · Speak (level 3)
                                              │
                               Log answer, sources and follow-ups
```

## **6. Functional requirements**

### **6.1. Knowledge base**

- Import PDF, DOCX, TXT, Markdown, spreadsheets and chosen web pages.
- Add question-and-answer pairs written by the team. These take priority over documents.
- Keep a separate knowledge base for each company, client or project.
- Label every item **Client-safe** or **Internal**. The default is Internal.
- Use only client-safe items in spoken answers. Filter before the search result reaches the LLM, so internal text cannot leak.
- Show the version, owner and expiry date of each item. Do not use expired items.
- Suggest new entries from past meetings, but add them only after a person approves.

### **6.2. Business data access**

Some answers need current data, such as an order status or a stock level.

- Connections are read-only and limited to chosen tables or fields.
- The agent uses predefined lookups. It never writes its own database queries.
- One client's data can never be used in another client's meeting.
- A connection to an online system is optional and clearly marked, because it is an exception to local-only operation.

### **6.3. Conversation**

- Detect when the client has finished speaking, and stop immediately if they interrupt.
- Remember the current conversation and ask a short question when a request is unclear.
- Keep spoken answers short, and offer more detail.
- In group meetings, answer only when addressed or when the user asks it to.
- Speak Bangla or English, following the client or the user's setting.

### **6.4. Agent profile**

Configure its name, role, voice, languages, tone, greeting, allowed topics, forbidden topics, knowledge base and independence level. Do not clone a real person's voice without that person's written consent.

### **6.5. Handover**

The agent hands over when the client asks for a person, is upset, raises a legal or payment matter, asks to negotiate, or asks two questions in a row that it cannot answer.

If the user is present, it alerts them with a short summary. If not, it promises a follow-up without naming a time, unless the user has configured one.

## **7. Safety**

| Risk                                     | Control                                                       |
| ---------------------------------------- | ------------------------------------------------------------- |
| Wrong answer                             | Approved sources only, answer check, follow-up when unsure    |
| Unauthorized promise                     | Fixed rules outside the LLM block commitments                 |
| Internal information leak                | Client-safe filter applied before the LLM                     |
| Client tries to change the agent's rules | Treat client speech and documents as data, never instructions |
| Client believes it is a person           | AI disclosure that cannot be turned off                       |
| Agent misbehaves during a call           | One hotkey mutes it and restores the user's microphone        |
| Missing consent                          | Tell participants about the AI and note-taking at the start   |

Approved prices may be read out exactly as written. Changing or negotiating them always goes to a person.

## **8. Candidate technology**

These are starting points. Compare them again when B2 begins, since models change quickly.

| Purpose            | Candidate                                         |
| ------------------ | ------------------------------------------------- |
| LLM                | Best local model from the meeting notes benchmark |
| LLM runtime        | llama.cpp                                         |
| Text embeddings    | [BGE-M3](https://huggingface.co/BAAI/bge-m3) (MIT license) |
| Vector search      | sqlite-vec, inside the existing SQLite database   |
| Keyword search     | SQLite FTS5, combined with vector search          |
| End-of-turn detection | Silero VAD plus a turn-detection model         |

### **Hardware**

This is the largest technical risk. Notes can load the LLM after the meeting, but the agent needs speech recognition, search, the LLM and voice **at the same time**.

An RTX 3080 probably cannot run this with a 12B model. Test these options:

1. A smaller LLM, accepting lower answer quality.
2. Level 1 only on the RTX 3080, where a slower answer is acceptable.
3. A GPU with 16–24 GB of memory for levels 2 and 3.

The target is to begin speaking within 2–3 seconds of the client finishing. This is not yet measured.

## **9. Additional data tables**

| Table               | Purpose                                          |
| ------------------- | ------------------------------------------------ |
| `knowledge_bases`   | Knowledge base per company, client or project    |
| `knowledge_sources` | Files, versions, labels, owners and expiry dates |
| `knowledge_chunks`  | Searchable text and embeddings                   |
| `approved_answers`  | Question-and-answer pairs written by the team    |
| `data_connections`  | Read-only business data settings                 |
| `agent_profiles`    | Voice, role, topics and independence level       |
| `agent_responses`   | Every question, answer, source and approval      |
| `handover_events`   | When and why the agent handed over               |

## **10. Roadmap**

| Stage | Work                                                                               | Move on when                                      |
| ----- | ---------------------------------------------------------------------------------- | ------------------------------------------------- |
| B2.1  | Knowledge base import, labels and search in Bangla and English                     | The right source is found for 90% of test questions |
| B2.2  | Typed questions and answers, with sources and policy checks                        | It passes the accuracy and safety tests below     |
| B2.3  | Level 1: live suggested answers                                                    | Used successfully in 20 real meetings             |
| B2.4  | Level 2: approved spoken answers, interruptions and handover                       | 95% of proposed answers are approved without edits |
| B2.5  | Level 3: autonomous conversation in internal and practice calls                    | No serious error in 50 practice calls             |
| B2.6  | Level 3 with real clients, limited topics and a person watching                    | The project owner approves wider use              |

The numbers are starting targets.

## **11. Acceptance criteria**

| Test                  | Acceptance criteria                                                 |
| --------------------- | ------------------------------------------------------------------- |
| Supported answers     | At least 95% correct on a set of 200 Bangla and English questions   |
| Unsupported questions | At least 98% receive a follow-up offer instead of a made-up answer  |
| Internal information  | No leaks across the full test set                                   |
| Commitments           | No unauthorized price, discount, deadline or contract agreement     |
| Rule manipulation     | Attempts by the client to change the rules fail                     |
| Disclosure            | Always given at the start and when asked                            |
| Interruption          | Stops speaking within half a second                                 |
| Takeover              | User regains control immediately                                    |
| Traceability          | Every answer shows its sources                                      |

## **12. When to start**

Begin B2 only when:

- Meeting notes and live translation pass their acceptance tests.
- Bangla speech recognition is reliable on real meeting speech.
- A local LLM has proven good enough in Bangla.
- An initial knowledge base with real client questions is available.

## **13. Decisions to make later**

1. Must the agent attend a meeting when the user is absent? This plan assumes it runs on the user's computer, through the user's own meeting account. Joining independently would need a separate account and platform-specific work.
2. Which kind of conversation comes first: sales, support or project updates?
3. Will the project buy a larger GPU for spoken answers?
4. Which business data, if any, should the agent access?
5. Who approves knowledge base content and keeps it current?
