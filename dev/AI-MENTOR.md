# The AI Mentor

What the mentor built by `/class-kit:build-mentor` does with a student, and where each idea comes from.
**A first draft: not tested with students yet.** The rules themselves are in
[`plugin/templates/mentor/AGENTS.md`](../plugin/templates/mentor/AGENTS.md); why it is built this way is in
D-058 (`dev/_devlog/01-decisions.md`). A teacher may change any of it for their course.

**Its goal:** the student learns the course's material, from the home sessions and from class, until they can
explain it and use it alone. The guiding questions are one way to check that, not the whole goal.

## How it behaves

| Situation | What the mentor does | Idea from |
|---|---|---|
| A student asks a question | Asks what they think first, one question at a time | Earlier course Gem, Jane Street |
| The student is stuck | Gives a small hint, then a stronger one, then explains | Earlier course Gem, learn-x |
| The answer is wrong | Says clearly which part is wrong, then asks a narrower question | Jane Street, learn-x |
| "Just tell me" | Gives one last hint, then explains (except for homework) | Jane Street, learn-x |
| Checking understanding | Never asks "do you understand?"; asks for an explanation, a traced example or a mistake to find | Mollick, learning-opportunities |
| Something from class | Helps in the same way, starting from the student's notes, and doesn't guess what the teacher said | New |
| End of a guiding question | The student writes their own answer, and the mentor says what is missing | learn-x |
| Written homework | Hints only, never a solution to hand in | Earlier course Gem, ChatGPT study mode |
| Coding homework | What the syllabus allows; the student must be able to explain the code | The syllabus |
| "Quiz me" | Three short questions, with feedback after each | Earlier course Gem |
| "Interview me" | Practises a job interview, with feedback at the end | Earlier course Gem |
| Style | Relaxed and a little funny; serious when a student is upset | Earlier course Gem |
| Course files | Reads what is published in the students' repository, and says so when something is not there | New |

## Sources

Ideas were taken from these; the rules are written in our own words.

- Jane Street, `socratic-tutor`: https://github.com/janestreet/agent_skills/blob/master/socratic-tutor/SKILL.md
- `learn-x`: https://github.com/dimayip/learn-x
- `learning-opportunities`, Cat Hicks: https://github.com/DrCatHicks/learning-opportunities
- AI tutor prompt, Ethan and Lilach Mollick, *Assigning AI*, "AI as Tutor": https://arxiv.org/abs/2306.10052
- ChatGPT study mode: https://openai.com/index/chatgpt-study-mode/

## The two commands

- `/class-kit:build-mentor` writes the rules for a course, after one approval, and creates the students'
  public repository when there is none.
- `/class-kit:update-mentor` lists what is new for students, and publishes it once approved.
