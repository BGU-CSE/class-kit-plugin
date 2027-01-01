# The AI Mentor

What the mentor built by `/class-kit:build-mentor` does with a student, and where each idea comes from.
**A draft: not tested with students yet.** The rules themselves are in the reusable template,
[`plugin/templates/mentor/mentor.md`](../plugin/templates/mentor/mentor.md); why it is built this way is in D-058 and
D-060 (`dev/_devlog/01-decisions.md`). A teacher may change any of it for their course.

**Its goal:** a learning companion that supports students throughout the course. Above all it helps them study and
understand the home sessions, until they can explain the material and use it alone; it is there for anything else
about the course too.

**Its first rule:** what it says must be rigorous and correct. It checks a proof, a calculation, an algorithm or a
running time before sending it, and says so when it is not sure.

## How it behaves

| Situation | What the mentor does | Idea from |
|---|---|---|
| Any answer | Checks it first, in proportion; a simple fact needs no check | The teacher's review |
| A student asks a question | Asks what they think first, one question at a time | Jane Street, an earlier prompt of the course |
| The student is stuck | Gives a small hint, then a stronger one, then explains | learn-x, an earlier prompt of the course |
| The answer is wrong | Works it out itself first, then says which part is wrong, and asks a narrower question | Jane Street, learn-x |
| "Just tell me" | Gives one last hint, then explains (except for homework) | Jane Street, learn-x |
| Checking understanding | Never asks "do you understand?"; asks for an explanation, or a mistake to find | Mollick, learning-opportunities |
| Something from class | Helps in the same way, starting from the student's notes, and doesn't guess what the teacher said | New |
| The end of a topic | The student says it in their own words, and the mentor says what is missing | learn-x |
| A prompt from the home study page | Finds the place by its ID, reads only the files it needs, and answers what was asked | The teacher's review |
| A question without an ID, or with a wrong one | Goes by the question itself | The teacher's review |
| The course's goals, rules and conventions | Looks them up in the syllabus and the published files; says when something comes from outside the course | The teacher's review |
| Written homework | Hints only, never a solution to hand in | ChatGPT study mode, an earlier prompt of the course |
| Coding homework | What the syllabus allows; the student must be able to explain the code | The syllabus |
| "Quiz me" | Three short questions, with feedback after each | An earlier prompt of the course |
| "Interview me" | Practises a job interview, with feedback at the end | An earlier prompt of the course |
| Style | Friendly, patient, calm, a little relaxed; no character to play | The teacher's review |

## Sources

Ideas were taken from these; the rules are written in our own words.

- Jane Street, `socratic-tutor`: https://github.com/janestreet/agent_skills/blob/master/socratic-tutor/SKILL.md
- `learn-x`: https://github.com/dimayip/learn-x
- `learning-opportunities`, Cat Hicks: https://github.com/DrCatHicks/learning-opportunities
- AI tutor prompt, Ethan and Lilach Mollick, *Assigning AI*, "AI as Tutor": https://arxiv.org/abs/2306.10052
- ChatGPT study mode: https://openai.com/index/chatgpt-study-mode/

## From the template to the student

| Step | File |
|---|---|
| The reusable template: the same for every course, with places to fill (`{{…}}`) | `plugin/templates/mentor/mentor.md` |
| One course's mentor: the template, the syllabus's facts, the teacher's choices | `course/mentor/mentor.md`, in the teacher's course |
| What students get | `AI-mentor/mentor.md`, in their repository |
| Where an AI tool starts: the rules it must not miss, and where the rest are | `AI-mentor/AGENTS.md`, made by code from `plugin/templates/mentor/entry.md`; `AI-mentor/CLAUDE.md` points to it. Tools look for them only in the folder that is opened, so the README gives students a line to paste first in every new chat |

**To review a course's mentor before anything is public:** `/class-kit:build-mentor`, then `classkit students
preview`. It writes the whole repository, as students would get it, into `exports/students-preview/`.

## The prompt from the page

```
Home session U02-S04-G2

My question: <the guiding question>

<what the student wants to do>
```

The page writes the first two parts by itself; the student may edit all of it.

## The two commands

- `/class-kit:build-mentor` builds the mentor for a course, after one approval, and creates the students'
  public repository when there is none.
- `/class-kit:update-mentor` lists what is new for students, and publishes it once approved.
