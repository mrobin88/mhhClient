/** Weekly hours: { fri: [['20:00', '04:00']] }. An end at or before the start is the next day. */
export type Hours = Record<string, [string, string][]>

export const DAYS: [string, string][] = [
  ['mon', 'Monday'], ['tue', 'Tuesday'], ['wed', 'Wednesday'], ['thu', 'Thursday'],
  ['fri', 'Friday'], ['sat', 'Saturday'], ['sun', 'Sunday'],
]
const DAY = 1440
const WEEK = DAY * 7

/** Every half hour, as [value, label]. */
export const TIMES: [string, string][] = Array.from({ length: 48 }, (_, i) => {
  const value = `${String(Math.floor(i / 2)).padStart(2, '0')}:${i % 2 ? '30' : '00'}`
  return [value, clock(value)]
})

export function clock(value: string): string {
  const [h, m] = value.split(':').map(Number)
  if (!m && h === 0) return 'midnight'
  if (!m && h === 12) return 'noon'
  return `${h % 12 || 12}${m ? `:${String(m).padStart(2, '0')}` : ''} ${h < 12 ? 'am' : 'pm'}`
}

export const range = ([start, end]: [string, string]) =>
  start === end ? 'Any time' : `${clock(start)} to ${clock(end)}`

const minutes = (value: string) => Number(value.slice(0, 2)) * 60 + Number(value.slice(3))

function span(day: string, start: string, end: string): [number, number] {
  const from = DAYS.findIndex(([key]) => key === day) * DAY + minutes(start)
  const to = from - minutes(start) + minutes(end)
  return [from, to > from ? to : to + DAY]
}

/** Can they work the whole shift? Joins back-to-back times, including past midnight and into Monday. */
export function covers(hours: Hours, day: string, start: string, end: string): boolean {
  const [from, to] = span(day, start, end)
  const spans = Object.entries(hours)
    .flatMap(([key, times]) => times.map(([a, b]) => span(key, a, b)))
    .flatMap(([a, b]) => [-WEEK, 0, WEEK].map((shift) => [a + shift, b + shift]))
    .sort((x, y) => x[0] - y[0])
  let reached = from
  for (const [a, b] of spans) {
    if (a > reached) break
    reached = Math.max(reached, b)
  }
  return reached >= to
}

/** "Mon to Fri, 8 am to 4 pm". Days with the same hours are said together. */
export function summary(hours: Hours): string {
  const groups: { times: string; days: number[] }[] = []
  DAYS.forEach(([key], i) => {
    if (!hours[key]?.length) return
    const times = hours[key].map(range).join(' and ')
    const same = groups.find((group) => group.times === times)
    if (same) same.days.push(i)
    else groups.push({ times, days: [i] })
  })
  const short = (i: number) => DAYS[i][1].slice(0, 3)
  return groups
    .map(({ times, days }) => {
      const inRow = days.length > 2 && days[days.length - 1] - days[0] === days.length - 1
      const said = days.length === 7 ? 'Every day' : inRow ? `${short(days[0])} to ${short(days[days.length - 1])}` : days.map(short).join(', ')
      return `${said}, ${times === 'Any time' ? 'any time' : times}`
    })
    .join('; ')
}
