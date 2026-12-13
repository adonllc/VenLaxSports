export const SCORING = {
  play_more: { label: "Play More", rule: "Most completed matches wins; ties go to more wins." },
  most_wins: { label: "Most Wins", rule: "Most match wins; ties go to fewer matches played." },
  points: { label: "Points", rule: "3 points for a win, 1 for a loss." },
};

const day = (d) => new Date(`${d}T12:00:00`).toLocaleDateString("en-US", { month: "short", day: "numeric" });

export const cupDates = (c) => (c.starts_on === c.ends_on ? day(c.starts_on) : `${day(c.starts_on)} to ${day(c.ends_on)}`);
