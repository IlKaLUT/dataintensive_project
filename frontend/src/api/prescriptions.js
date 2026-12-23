import { api } from './client'

export function myPrescriptions() {
  return api('/prescription/mine')
}

export function issuedPrescriptions() {
  return api('/prescription/issued')
}

export function patientPrescriptions(patientId) {
  return api(`/prescription/patient/${patientId}`)
}

export function getPrescription(id) {
  return api(`/prescription/${id}`)
}

export function createPrescription(payload) {
  return api('/prescription/create', { method: 'POST', body: payload })
}

export function fillablePrescriptions(email) {
  return api(`/prescription/fill?email=${encodeURIComponent(email)}`)
}

export function dispensePrescription(prescriptionId) {
  return api(`/prescription/${prescriptionId}/dispense`, { method: 'POST' })
}
