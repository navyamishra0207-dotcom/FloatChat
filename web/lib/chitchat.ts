// Friendly replies to small talk ("hi", "thanks", "who are you"). Fixed text, so it works without the language
// model and can never state a data value. It only fires when the WHOLE message is small talk; anything that
// also asks for data falls through to the normal question router.

type Rule = { test: RegExp; replies: string[] };

const OFFER = "I can answer questions about ocean temperature and salinity from Argo floats in the Arabian Sea and the Bay of Bengal. Pick one below or ask your own.";

const RULES: Rule[] = [
  { // how are you (checked before plain greetings so "hi how are you" gets this answer)
    test: /^(?:(?:hi|hello|hey|hiya|yo|sup)\s+)?(?:how\s+(?:are|r)\s+(?:you|u|ya)(?:\s+(?:doing|today|going))?|how'?s\s+it\s+going|how\s+do\s+you\s+do|what'?s\s+up|whats\s+up|wassup|sup)$/,
    replies: [`I'm doing well, thanks for asking! ${OFFER}`, `All good here, thank you! ${OFFER}`],
  },
  {
    test: /^(?:(?:hi|hello|hey|hiya|yo|hola|namaste|howdy|greetings|good\s+(?:morning|afternoon|evening|day))(?:\s+(?:there|everyone|all|friend|floatchat|bot|buddy))?)$/,
    replies: [`Hi there! 👋 ${OFFER}`, `Hello! Nice to meet you. ${OFFER}`, `Hey! ${OFFER}`],
  },
  {
    test: /^(?:thanks?|thank\s*you|thank\s*u|thx|ty|tysm|cheers|much\s+appreciated|appreciate\s+it|thanks?\s+(?:a\s+lot|so\s+much|again)|thank\s+you\s+(?:so|very)\s+much)$/,
    replies: ["You're welcome! Ask me anything else about the data whenever you like.", "Happy to help! Want to look at another year, depth or sea?"],
  },
  {
    test: /^(?:bye|goodbye|good\s*bye|see\s+(?:you|ya)(?:\s+(?:later|soon))?|cya|take\s+care|good\s*night|gn|talk\s+later|ttyl)$/,
    replies: ["Goodbye! Come back any time to explore the data.", "See you later! Your conversation is saved in this browser."],
  },
  {
    test: /^(?:who\s+are\s+(?:you|u)|what\s+are\s+(?:you|u)|what(?:'?s|\s+is)\s+your\s+name|your\s+name|what\s+should\s+i\s+call\s+you|introduce\s+yourself|tell\s+me\s+about\s+yourself|are\s+(?:you|u)\s+(?:a\s+)?(?:bot|robot|ai|human|real|chatgpt|gpt|claude|gemini))$/,
    replies: [`I'm FloatChat, an assistant for exploring Argo ocean-float data. I'm an AI, and I only state numbers that come from the data loaded on this site. ${OFFER}`],
  },
  {
    test: /^(?:sorry|my\s+bad|oops|apologies|excuse\s+me|pardon(?:\s+me)?)$/,
    replies: ["No problem at all! What would you like to know?"],
  },
  {
    test: /^(?:ok(?:ay)?|k|cool|nice|great|awesome|good|got\s+it|alright|fine|perfect|wow|amazing|interesting|sweet|neat|makes\s+sense|i\s+see|understood|sounds\s+good|lol|haha+|hmm+)$/,
    replies: ["Glad that helps! Want to look at anything else? Try one of the suggestions below."],
  },
  {
    test: /^(?:you(?:'?re|\s+are)\s+(?:great|awesome|amazing|good|smart|helpful|the\s+best|cool|nice)|good\s+(?:job|bot)|well\s+done|love\s+(?:it|this|you)|i\s+love\s+(?:it|this|you)|nice\s+(?:work|job)|great\s+(?:job|work))$/,
    replies: ["Thank you, that's kind of you! I'm here whenever you want to dig into the data."],
  },
  {
    test: /^(?:yes|yeah|yep|yup|sure|please|go\s+ahead|no|nope|nah|maybe|not\s+really)$/,
    replies: ["Okay! Tell me what you'd like to see, or pick one of the suggestions below."],
  },
  {
    test: /^(?:are\s+(?:you|u)\s+(?:there|alive|working|online|ready)|anyone\s+(?:there|home)|hello\s*\?+|test(?:ing)?(?:\s+\d+)?|ping)$/,
    replies: ["Yes, I'm here and working! What would you like to know about the ocean data?"],
  },
];

/** Lowercase, drop emoji and punctuation, squeeze stretched letters ("heyyy" -> "hey"). */
export function normalise(text: string): string {
  return text
    .toLowerCase()
    .replace(/[\u2019`]/g, "'")
    .replace(/[^\p{L}\p{N}'\s]/gu, " ")
    .replace(/(\p{L})\1{2,}/gu, "$1")
    .replace(/\s+/g, " ")
    .trim();
}

export function smallTalk(question: string): string | null {
  if (question.length > 60) return null;
  const q = normalise(question);
  if (!q) return null;
  // "hiii" / "heyy" / "hellooo" lose their extra letters above; "hii" and "heyy" (two) are handled here.
  const forms = [q, q.replace(/\b(hi|hey|yo)\1+\b/g, "$1").replace(/\bhelloo+\b/g, "hello").replace(/\bhii+\b/g, "hi").replace(/\bheyy+\b/g, "hey")];
  for (const rule of RULES) {
    if (forms.some((f) => rule.test.test(f))) return rule.replies[q.length % rule.replies.length];
  }
  return null;
}
