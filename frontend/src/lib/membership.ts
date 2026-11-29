import { api } from './api'

export type MembershipCapabilities = {
  can_manage_project_members: boolean
  can_invite_organization_members: boolean
}
export type Invitation = { id: string; email: string; scope: string; state: string; expires_at: string }
export type InvitationPage = { items: Invitation[]; next_offset: number | null }
export type MembershipResult = {
  result: 'added' | 'already_member' | 'invited'
  user_id: string | null
  email: string | null
  invitation_id: string | null
}

export const getMembershipCapabilities = () => api<MembershipCapabilities>('/api/users/capabilities')
export const getInvitations = (organization = false, offset = 0) =>
  api<InvitationPage>(`/api/users/invitations?organization=${organization}&offset=${offset}`)
export const addPerson = (email: string, organization: boolean, retryKey: string) =>
  api<MembershipResult>(organization ? '/api/users/organization-invitations' : '/api/users/members', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json', 'Idempotency-Key': retryKey },
    body: JSON.stringify({ email }),
  })
export const cancelInvitation = (invitation: Invitation) =>
  api<Invitation>(`/api/users/invitations/${encodeURIComponent(invitation.id)}?organization=${invitation.scope === 'organization'}`, { method: 'DELETE' })
