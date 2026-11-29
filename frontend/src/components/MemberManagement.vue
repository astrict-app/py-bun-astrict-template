<script setup lang="ts">
import { computed, nextTick, onMounted, ref, watch } from 'vue'
import { Button } from '@/components/ui/button'
import { addPerson, cancelInvitation, getInvitations, getMembershipCapabilities } from '@/lib/membership'
import type { Invitation, MembershipCapabilities, MembershipResult } from '@/lib/membership'

// The app can attach its own business-project workflow here. An invitation
// is pending, so only added/already_member outcomes have an active user_id.
const emit = defineEmits<{ completed: [result: MembershipResult] }>()
const capabilities = ref<MembershipCapabilities | null>(null)
const email = ref('')
const organization = ref(false)
const invitations = ref<Invitation[]>([])
const listState = ref<'loading' | 'ready' | 'error'>('loading')
const inviteInput = ref<HTMLInputElement | null>(null)
const nextOffset = ref<number | null>(null)
const loading = ref(true)
const busy = ref(false)
const error = ref('')
const notice = ref('')
let retryKey = ''
const canManage = computed(() => capabilities.value?.can_manage_project_members || capabilities.value?.can_invite_organization_members)
const message = (cause: unknown) => cause instanceof Error ? cause.message : 'Something went wrong. Try again.'

watch([email, organization], () => { retryKey = '' })

async function load() {
  loading.value = true
  error.value = ''
  try {
    capabilities.value = await getMembershipCapabilities()
    if (!capabilities.value.can_manage_project_members) organization.value = true
    else if (!capabilities.value.can_invite_organization_members) organization.value = false
    if (canManage.value) await loadInvitations()
  } catch (cause) { error.value = message(cause) }
  finally { loading.value = false }
}

async function loadInvitations(append = false) {
  listState.value = 'loading'
  try {
    const page = await getInvitations(organization.value, append ? nextOffset.value ?? 0 : 0)
    invitations.value = append ? [...invitations.value, ...page.items] : page.items
    nextOffset.value = page.next_offset
    listState.value = 'ready'
  } catch (cause) {
    listState.value = 'error'
    throw cause
  }
}

async function changeScope() {
  error.value = ''
  notice.value = ''; invitations.value = []; nextOffset.value = null
  busy.value = true
  try { await loadInvitations() }
  catch (cause) { error.value = message(cause) }
  finally { busy.value = false }
}

async function submit() {
  busy.value = true
  error.value = ''; notice.value = ''
  // Keep the key after an ambiguous network failure; retrying must not resend.
  retryKey ||= crypto.randomUUID()
  try {
    const result = await addPerson(email.value.trim(), organization.value, retryKey)
    email.value = ''; retryKey = ''
    notice.value = result.result === 'invited'
      ? (organization.value ? 'Invitation sent. Organization membership starts after acceptance; app access is a separate step.' : 'Invitation sent. App access starts after acceptance.')
      : result.result === 'already_member' ? 'This person already has app access.' : 'Person added. They can now open the app.'
    emit('completed', result)
    await loadInvitations()
  } catch (cause) { error.value = message(cause) }
  finally { busy.value = false }
}

async function cancel(invitation: Invitation) {
  busy.value = true; error.value = ''
  try {
    await cancelInvitation(invitation)
    notice.value = 'Invitation cancelled.'
    await loadInvitations()
  } catch (cause) { error.value = message(cause) }
  finally {
    busy.value = false
    await nextTick()
    inviteInput.value?.focus()
  }
}

async function more() {
  busy.value = true
  error.value = ''
  try { await loadInvitations(true) }
  catch (cause) { error.value = message(cause) }
  finally { busy.value = false }
}
onMounted(load)
</script>

<template>
  <section class="border-t border-border py-10" aria-labelledby="people-heading" :aria-busy="loading || busy">
    <div class="flex flex-wrap items-center justify-between gap-4">
      <div>
        <h2 id="people-heading" class="text-2xl font-semibold tracking-tight">People</h2>
        <p class="mt-2 max-w-prose text-sm leading-6 text-muted-foreground">Give colleagues and guests access to your app.</p>
      </div>
      <Button variant="outline" :aria-disabled="busy || loading" @click="!busy && !loading && load()">{{ loading ? 'Refreshing…' : 'Refresh' }}</Button>
    </div>
    <p v-if="loading" class="mt-6 text-sm text-muted-foreground" role="status">Checking your access…</p>
    <p v-else-if="capabilities && !canManage" class="mt-6 text-sm leading-6 text-muted-foreground">An internal Astrict administrator can add people. Ask your administrator if you need this permission.</p>
    <template v-if="!loading && canManage">
      <form class="mt-7 grid max-w-2xl gap-4" @submit.prevent="submit">
        <div v-if="capabilities?.can_manage_project_members && capabilities.can_invite_organization_members" class="grid gap-2">
          <label for="membership-scope" class="text-sm font-medium">Access to grant</label>
          <select id="membership-scope" v-model="organization" :disabled="busy" class="min-h-11 w-full rounded-md border border-input bg-background px-3 text-sm focus-visible:outline-2 focus-visible:outline-ring" @change="changeScope">
            <option :value="false">This app — colleague or external guest</option>
            <option :value="true">Organization — new internal colleague</option>
          </select>
        </div>
        <p class="max-w-prose text-sm leading-6 text-muted-foreground">{{ organization ? 'Organization membership starts after acceptance. Add the person to the app separately when their membership is active.' : 'Existing Astrict accounts are added immediately. New people receive an invitation by email.' }}</p>
        <div class="grid gap-2">
          <label for="invite-email" class="text-sm font-medium">Email address</label>
          <div class="flex flex-col gap-3 sm:flex-row">
            <input id="invite-email" ref="inviteInput" v-model="email" type="email" autocomplete="email" required maxlength="320" :disabled="busy" class="min-h-11 min-w-0 flex-1 rounded-md border border-input bg-background px-3 text-base focus-visible:outline-2 focus-visible:outline-ring" aria-describedby="invite-help" />
            <Button type="submit" :disabled="busy || !email.trim()">{{ busy ? 'Working…' : organization ? 'Send invitation' : 'Add or invite person' }}</Button>
          </div>
          <p id="invite-help" class="text-sm text-muted-foreground">Application roles are assigned separately after membership is active.</p>
        </div>
      </form>
      <div class="mt-9">
        <h3 class="text-base font-semibold">Pending invitations</h3>
        <p v-if="listState === 'loading'" class="mt-3 text-sm text-muted-foreground" role="status">Loading invitations…</p>
        <p v-else-if="listState === 'error'" class="mt-3 text-sm text-muted-foreground">Invitations could not be refreshed. Use Refresh to try again.</p>
        <p v-else-if="!invitations.length" class="mt-3 text-sm text-muted-foreground">No pending invitations.</p>
        <ul v-if="invitations.length" class="mt-3 divide-y divide-border">
          <li v-for="invitation in invitations" :key="invitation.id" class="flex flex-wrap items-center justify-between gap-3 py-4">
            <div class="min-w-0 flex-1">
              <p class="break-all text-sm font-medium">{{ invitation.email }}</p>
              <p class="mt-1 text-sm text-muted-foreground">Awaiting acceptance · Expires {{ new Date(invitation.expires_at).toLocaleDateString() }}</p>
            </div>
            <Button variant="outline" :disabled="busy" :aria-label="`Cancel invitation for ${invitation.email}`" @click="cancel(invitation)">Cancel invitation</Button>
          </li>
        </ul>
        <Button v-if="nextOffset !== null" class="mt-4" variant="outline" :disabled="busy" @click="more">Show more</Button>
      </div>
    </template>
    <p v-if="error" class="mt-5 max-w-prose text-sm leading-6 text-destructive" role="alert">{{ error }} <button v-if="!capabilities" type="button" class="underline underline-offset-2 focus-visible:outline-2 focus-visible:outline-ring" @click="load">Try again</button></p>
    <p v-if="notice" class="mt-5 max-w-prose text-sm leading-6" role="status">{{ notice }}</p>
  </section>
</template>
