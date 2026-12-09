export interface StaffUser {
  id: number
  username: string
  display_name: string
  role: string
  is_superuser?: boolean
  accent_color?: string
  dashboard_collapsed?: string[]
  dashboard_order?: string[]
}
