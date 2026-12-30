import { getApiUrl } from '../config/api'
import type { Hours } from './hours'

export interface Credential { id: number; name: string; issuer: string; expires_on: string | null; has_file?: boolean }
export interface Experience { title: string; company: string; start: string; end: string; details: string }
export interface Education { school: string; study: string; year: string }
export interface Job {
  id: number; title: string; company: string; credential: string; details: string; is_open: boolean; applied?: boolean
  field: string; field_label: string; kind: string; kind_label: string; area: string; area_label: string; address: string
  /** As text, and the most it pays by the hour for comparing. */
  pay: string; hourly: number
  hours: Hours
}
type Choices = [string, string][]
export interface JobChoices { fields: Choices; kinds: Choices; areas: Choices }
export interface JobDraft {
  title: string; field: string; kind: string; pay_min: string; pay_max: string; pay_per: string
  area: string; address: string; hours: Hours; credential: string; details: string
}
export interface Contact {
  id: number; source: 'applied' | 'employer'; source_label: string; about: string
  status: string; status_label: string; shared: boolean; created_at: string
  ended_by: '' | 'client' | 'employer'; unread: boolean
  company?: string; name?: string; phone?: string; email?: string; job?: number | null; profile?: Person | null
  hire_form?: null | (Record<string, unknown> & { id: number; signer_name: string; done: boolean })
}
export interface Thread {
  ended_by: string
  messages: { id: number; sender: 'client' | 'employer'; body: string; created_at: string }[]
}
export interface Address { address: string; city: string; state: string; zip_code: string }
/** Someone in search results. */
export interface Person {
  slug: string; name: string; headline: string; color: string; fields: string[]; hours: Hours
  skills: string[]; languages: string[]; photo_version: number; credentials: Credential[]; listed: boolean
  more: string
}
/** Their whole page, as employers and the public link see it. */
export interface FullPerson extends Person {
  photo: string; about: string; hours_note: string; experience: Experience[]; education: Education[]
  has_resume: boolean; contact?: number | null
  /** Only for employers this person applied to or shared their details with. */
  phone?: string; email?: string; applied?: string[]
}
export interface MyProfile {
  slug: string; headline: string; about: string; color: string; fields: string[]; hours: Hours; hours_note: string
  experience: Experience[]; education: Education[]; skills: string[]; languages: string[]
  photo: string; show_resume: boolean
  status: 'open' | 'hired' | 'off'; open_until: string | null; proof_at: string | null
}
export type Suggested = Pick<MyProfile, 'headline' | 'fields' | 'education' | 'experience' | 'languages'>
export interface MyPage {
  first_name: string; name: string; public_name: string
  profile: null | MyProfile
  /** From their MHH record, before they make a profile. */
  suggested: null | Suggested
  has_resume: boolean
  credentials: Credential[]; jobs: Job[]; contacts: Contact[]
  fields: [string, string][]; colors: [string, string][]; job_choices: JobChoices
}
export interface EmployerHome {
  company: string; people: Person[]; jobs: Job[]; contacts: Contact[]
  events: { id: number; kind: string; date: string; need: string; status: string; status_label: string }[]
  fields: string[]; credentials: string[]; job_choices: JobChoices
  last_address: Address | null
}

export type Role = 'client' | 'employer'
export class SignedOut extends Error {}
const keyFor = (role: Role) => `mhh-profiles-${role}`

/** Who is signed in on this tab. sessionStorage, so closing it on a shared computer signs them out. */
export const signedInAs = (): Role | null =>
  sessionStorage.getItem(keyFor('client')) ? 'client' : sessionStorage.getItem(keyFor('employer')) ? 'employer' : null

export function door(role: Role) {
  const key = keyFor(role)
  async function request(path: string, method: string, body?: unknown): Promise<Response> {
    const headers: Record<string, string> = {}
    const token = sessionStorage.getItem(key)
    if (token) headers.Authorization = `Token ${token}`
    const file = body instanceof FormData
    if (body && !file) headers['Content-Type'] = 'application/json'
    let response: Response
    try {
      response = await fetch(getApiUrl(`/api/${path}`), {
        method, headers, body: file ? body : body ? JSON.stringify(body) : undefined,
      })
    } catch {
      throw new Error('We could not reach MHH. Check your internet and try again.')
    }
    if (response.ok) return response
    const data = await response.json().catch(() => null)
    if (response.status === 401) {
      sessionStorage.removeItem(key)
      throw new SignedOut('Please sign in again.')
    }
    if (response.status === 429) throw new Error('Too many tries. Wait a minute and try again.')
    throw new Error(data?.detail || 'Something went wrong. Try again, or ask MHH staff.')
  }
  return {
    signIn: (token: string) => {
      sessionStorage.removeItem(keyFor('client'))
      sessionStorage.removeItem(keyFor('employer'))
      sessionStorage.setItem(key, token)
    },
    signOut: () => sessionStorage.removeItem(key),
    call: async <T>(path: string, method = 'GET', body?: unknown): Promise<T> =>
      (await request(path, method, body)).json(),
    /** A file, and the name the server gave it. */
    file: async (path: string): Promise<{ blob: Blob; name: string }> => {
      const response = await request(path, 'GET')
      const name = /filename="([^"]+)"/.exec(response.headers.get('Content-Disposition') ?? '')?.[1]
      return { blob: await response.blob(), name: name ?? 'file' }
    },
  }
}

export function save(blob: Blob, name: string) {
  const link = document.createElement('a')
  link.href = URL.createObjectURL(blob)
  link.download = name
  link.click()
  setTimeout(() => URL.revokeObjectURL(link.href), 60_000)
}

export const photoLink = (person: Person) =>
  person.photo_version ? getApiUrl(`/api/profiles/card/${person.slug}/photo/?v=${person.photo_version}`) : ''

export const day = (value: string) =>
  new Date(value.length === 10 ? `${value}T12:00` : value).toLocaleDateString('en-US', {
    month: 'short', day: 'numeric', year: 'numeric',
  })
export const month = (value: string) =>
  value ? new Date(`${value}-15T12:00`).toLocaleDateString('en-US', { month: 'short', year: 'numeric' }) : ''
