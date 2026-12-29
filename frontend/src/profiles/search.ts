/** Plain-words search. Employers: "friday night guard who speaks spanish". Clients: "weekend warehouse $25". */
import type { Job, Person } from './api'
import { covers, DAYS, type Hours } from './hours'

const FILLER = new Set(
  `a an and any anyone are as at available be can could do does experience experienced find for from has have hire hiring
  i in is job jobs know knows like looking me my near need needed needs of on or our people person shift shifts some someone speak
  speaker speakers speaking speaks that the their them they to want we who will with work worker workers working works
  would`.split(/\s+/),
)
/** Words people use for the same thing. */
const ALIKE = [
  ['guard', 'security'],
  ['cook', 'kitchen', 'restaurant', 'chef', 'food', 'server', 'barista'],
  ['janitor', 'janitorial', 'custodian', 'cleaning', 'cleaner', 'maintenance'],
  ['receptionist', 'reception', 'office', 'admin', 'administrative', 'secretary', 'clerical', 'desk'],
  ['construction', 'laborer', 'labor', 'builder', 'building'],
  ['chinese', 'cantonese', 'mandarin'],
  ['filipino', 'tagalog'],
]
const PARTS: Record<string, [string, string]> = {
  morning: ['08:00', '12:00'], afternoon: ['13:00', '17:00'], evening: ['18:00', '22:00'],
  night: ['22:00', '02:00'], overnight: ['22:00', '04:00'],
}
/** Wider than PARTS: a job that starts at 5 am is still a morning job. */
const JOB_PARTS: typeof PARTS = {
  morning: ['05:00', '12:00'], afternoon: ['12:00', '17:00'], evening: ['17:00', '22:00'],
  night: ['21:00', '05:00'], overnight: ['21:00', '05:00'],
}
const KEYS = DAYS.map(([key]) => key)
export const WEEKDAYS = KEYS.slice(0, 5)
export const WEEKEND = KEYS.slice(5)

const plain = (text: string) => text.toLowerCase().normalize('NFD').replace(/[\u0300-\u036f]/g, '')
const split = (text: string) => plain(text).split(/[^a-z0-9]+/).filter(Boolean)

/** cleaning, cleaner and cleaned all become clean. */
function stem(word: string) {
  const short = word.replace(/(ings?|ers?|ed|es|s)$/, '')
  return short.length >= 4 ? short : word.length > 3 ? word.replace(/s$/, '') : word
}

/** One letter wrong, missing, extra or swapped. */
function oneOff(a: string, b: string) {
  if (Math.abs(a.length - b.length) > 1) return false
  let i = 0
  while (i < a.length && a[i] === b[i]) i++
  if (a.slice(i + 1) === b.slice(i + 1) || a.slice(i + 1) === b.slice(i) || a.slice(i) === b.slice(i + 1)) return true
  return a[i] === b[i + 1] && a[i + 1] === b[i] && a.slice(i + 2) === b.slice(i + 2)
}

function sameWord(asked: string, word: string) {
  const root = stem(asked)
  // Short words have to match exactly, so "it" does not find "italian".
  if (root.length < 3) return word === asked
  return word.startsWith(root) || stem(word) === root || (asked.length >= 5 && word.length >= 5 && oneOff(asked, word))
}

function to24(hour: string, minute: string | undefined, half: string) {
  const h = (Number(hour) % 12) + (half === 'pm' ? 12 : 0)
  return `${String(h).padStart(2, '0')}:${minute ?? '00'}`
}

interface Asked {
  words: string[]
  days: string[]
  /** Hours they typed, like "6am to 2pm". */
  time: [string, string] | null
  /** Or a part of the day, like "morning". */
  part: string
  /** The day and time words, as they typed them. */
  label: string
}

export function understand(query: string, today = new Date()): Asked {
  let text = plain(query).replace(/\ba\.m\.?/g, 'am').replace(/\bp\.m\.?/g, 'pm').replace(/\bnoon\b/g, '12pm').replace(/\bmidnight\b/g, '12am')
  const todayKey = KEYS[(today.getDay() + 6) % 7]
  // "Mon-Fri" and "Friday to Sunday" mean the days between too.
  text = text.replace(
    /\b(mon|tue|wed|thu|fri|sat|sun)[a-z]*\s*(?:to|through|thru|-|–)\s*(mon|tue|wed|thu|fri|sat|sun)[a-z]*/g,
    (_, first, last) => {
      const from = KEYS.indexOf(first)
      return ` ${Array.from({ length: ((KEYS.indexOf(last) - from + 7) % 7) + 1 }, (_, i) => KEYS[(from + i) % 7]).join(' ')} `
    },
  )
  let time: [string, string] | null = null
  let part = ''
  text = text.replace(
    /\b(1[0-2]|[1-9])(?::([0-5]\d))?\s*(am|pm)?\s*(?:to|until|till|-|–)\s*(1[0-2]|[1-9])(?::([0-5]\d))?\s*(am|pm)\b/,
    (_, h1, m1, half1, h2, m2, half2) => {
      // "9 to 5pm" starts in the morning and "10 to 2am" starts at night.
      const other = half2 === 'am' ? 'pm' : 'am'
      const start = half1 ?? (Number(h1) % 12 < Number(h2) % 12 ? half2 : other)
      time = [to24(h1, m1, start), to24(h2, m2, half2)]
      return ' '
    },
  )
  const words: string[] = []
  const days = new Set<string>()
  const labels: string[] = []
  for (const word of split(text)) {
    const day = DAYS.find(([key, name]) => [key, name.toLowerCase(), `${name.toLowerCase()}s`, `${key}s`].includes(word) || (word.length === 4 && name.toLowerCase().startsWith(word)) || (word === 'thurs' && key === 'thu'))
    const piece = word.replace(/s$/, '')
    if (day && word !== 'suns') days.add(day[0])
    else if (/^weekends?$/.test(word)) WEEKEND.forEach((key) => days.add(key))
    else if (/^weekdays?$/.test(word)) WEEKDAYS.forEach((key) => days.add(key))
    else if (word === 'today') days.add(todayKey)
    else if (word === 'tonight') {
      days.add(todayKey)
      part = 'night'
    } else if (piece in PARTS) part = piece
    else if (!FILLER.has(word) && !words.includes(word)) {
      words.push(word)
      continue
    } else continue
    labels.push(word)
  }
  return { words, days: [...days], time, part, label: labels.join(' ') || (time ? 'those hours' : '') }
}

/** Any one of the days is enough: "weekend" means Saturday or Sunday. */
function personFits(hours: Hours, { days, time, part }: Asked) {
  const need = time ?? PARTS[part]
  return (days.length ? days : KEYS).some((key) => (need ? covers(hours, key, need[0], need[1]) : !!hours[key]?.length))
}

const minutes = (value: string) => Number(value.slice(0, 2)) * 60 + Number(value.slice(3))
/** Minutes two times of day share. An end at or before the start is the next day. */
function shared(a: [string, string], b: [string, string]) {
  const [from, start] = [minutes(a[0]), minutes(b[0])]
  const to = minutes(a[1]) + (minutes(a[1]) <= from ? 1440 : 0)
  const end = minutes(b[1]) + (minutes(b[1]) <= start ? 1440 : 0)
  return Math.max(...[-1440, 0, 1440].map((move) => Math.min(to, end + move) - Math.max(from, start + move)))
}

/** Does the job happen then? With several days asked, any one is enough. */
export function jobFits(hours: Hours, { days, time, part }: Pick<Asked, 'days' | 'time' | 'part'>) {
  return Object.entries(hours).some(([key, shifts]) => {
    if (days.length && !days.includes(key)) return false
    if (!time && !part) return true
    return shifts.some((shift) =>
      // Typed hours are when they are free, so the whole shift has to fit inside.
      time ? covers({ [key]: [time] }, key, shift[0], shift[1]) : shared(shift, JOB_PARTS[part]) >= 120,
    )
  })
}

/** Every shift of the job is inside the hours this person can work. */
export const fitsMe = (job: Hours, mine: Hours) =>
  Object.entries(job).every(([key, shifts]) => shifts.every(([start, end]) => covers(mine, key, start, end)))

interface Fields { top: string; rest: string }

/** Best matches first. `missing` is what they typed that this row does not have. */
function rank<T>(rows: T[], asked: Asked, fields: (row: T) => Fields, extras: { label: string; fits: (row: T) => boolean }[]) {
  const total = asked.words.length + extras.length
  if (!total) return rows.map((row) => ({ row, missing: [] as string[] }))
  return rows
    .map((row) => {
      const text = fields(row)
      const [top, rest] = [split(text.top), split(text.rest)]
      const missing: string[] = []
      let score = 0
      for (const word of asked.words) {
        const alike = ALIKE.find((group) => group.some((x) => stem(x) === stem(word))) ?? []
        if (top.some((x) => sameWord(word, x))) score += 3
        else if (rest.some((x) => sameWord(word, x))) score += 2
        else if (alike.some((other) => top.some((x) => stem(x) === stem(other)))) score += 1.5
        else missing.push(word)
      }
      for (const extra of extras) {
        if (extra.fits(row)) score += 3
        else missing.push(extra.label)
      }
      return { row, missing, score }
    })
    .filter((found) => found.missing.length < total)
    .sort((a, b) => a.missing.length - b.missing.length || b.score - a.score)
}

export function search(people: Person[], query: string) {
  const asked = understand(query)
  return rank(
    people, asked,
    (p) => ({
      top: [p.name, p.headline, ...p.fields, ...p.skills, ...p.languages, ...p.credentials.map((c) => c.name)].join(' '),
      rest: p.more,
    }),
    asked.label ? [{ label: asked.label, fits: (p) => personFits(p.hours, asked) }] : [],
  ).map(({ row, missing }) => ({ person: row, missing }))
}

export function searchJobs(jobs: Job[], query: string) {
  let least = 0
  // "$25", "over $25 an hour" and "25 an hour" all mean at least that much.
  const rest = query.replace(
    /(?:\b(?:over|above|at least|more than|min(?:imum)?)\s+)?(?:\$\s*(\d+(?:\.\d+)?)\s*\+?|\b(\d+(?:\.\d+)?)\s*(?=(?:an|per|\/)\s*(?:hour|hr)\b))(?:\s*(?:an|per|\/)\s*(?:hour|hr)\b)?/i,
    (_, dollars, plainNumber) => {
      least = Number(dollars ?? plainNumber)
      return ' '
    },
  )
  const asked = understand(rest)
  const extras = asked.label ? [{ label: asked.label, fits: (job: Job) => jobFits(job.hours, asked) }] : []
  if (least) extras.push({ label: `$${least} an hour or more`, fits: (job) => job.hourly >= least })
  return rank(jobs, asked, (j) => ({
    top: `${j.title} ${j.credential} ${j.field_label}`, rest: [j.company, j.kind_label, j.area_label, j.address, j.details].join(' '),
  }), extras)
    .map(({ row, missing }) => ({ job: row, missing }))
}
