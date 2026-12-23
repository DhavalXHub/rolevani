// Which details belong in which field. A label must match a whole pattern, because a wrong answer is worse than a blank.

const PRIVATE_QUESTION =
  /gender|sex\b|race|ethnic|disab|veteran|religio|caste|marital|pregnan|sexual|orientation|pronoun|birth|\bage\b|aadhaar|\bpan\b|passport|bank|account number|password|salary|ctc|compensation|visa|sponsor|authori[sz]ed|criminal|convict|relative|\brefer|emergency|parent|father|mother|spouse/i;

const FIELDS = [
  [/^(full |your |legal |candidate )?name$/, (facts) => facts.full_name],
  [/^(legal |preferred )?first name$|^given name$/, (facts) => splitName(facts.full_name)[0]],
  [/^(legal )?last name$|^surname$|^family name$/, (facts) => splitName(facts.full_name)[1]],
  [/^(your )?e-?mail( address)?$/, (facts) => facts.email],
  [/^(your )?(phone|mobile|contact)( number| no)?$/, (facts) => facts.phone],
  [/^(your )?linkedin( profile)?( url| link)?$/, (facts) => facts.linkedin],
  [/^(your )?github( profile)?( url| link)?$/, (facts) => facts.github],
  [/^(your )?(personal )?(website|portfolio)( url| link)?$/, (facts) => facts.website],
  [/^(current )?(city|location)( \(city\))?$/, (facts) => facts.city],
  [/^(current |latest )?(college|university|school)( name)?$/, (facts) => facts.studies[0]?.school],
  [/^(degree|current degree|course)$/, (facts) => facts.studies[0]?.course],
  [/^(expected )?(graduation year|year of graduation)$/, (facts) => facts.studies[0]?.end_year?.toString()],
  [
    /^(cover letter|cover note|additional information|message to (the )?hiring (manager|team))$/,
    (_, request) => request.note,
  ],
];

function splitName(name) {
  const words = name.trim().split(/\s+/);
  return words.length < 2 ? [words[0] ?? "", ""] : [words.slice(0, -1).join(" "), words.at(-1)];
}

function cleanLabel(text) {
  return text
    .toLowerCase()
    .replace(/[*✱:?]/g, " ")
    .replace(/\((optional|required)\)|\boptional\b|\brequired\b/g, " ")
    .replace(/\s+/g, " ")
    .trim();
}

/** Return the value for a label, or "" when we do not know or should not say. */
// biome-ignore lint/correctness/noUnusedVariables: fill.js, loaded after this file, uses it.
function answerFor(label, request) {
  const text = cleanLabel(label);
  if (!text || PRIVATE_QUESTION.test(text)) return "";
  const field = FIELDS.find(([pattern]) => pattern.test(text));
  if (field) return field[1](request.facts, request) || "";
  const prepared = request.answers.find((entry) => cleanLabel(entry.question) === text);
  return prepared?.answer ?? "";
}
