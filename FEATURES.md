# VoxBook AI — Feature Catalog

1. **Multi-Business Demo Verticals**: Pre-seeded clinic (*Harborview Dental Care*), salon (*Atelier K Salon*), and consultancy (*Northstar Tax & Legal*) profiles with custom schedules and greetings.
2. **Real-Time Voice Orb & WebSocket Console (`/assistant`)**: Live mic speech recognition trigger, barge-in interruption, spoken TTS toggle, clickable open slot suggestion chips, and structured confirmation cards.
3. **Zero-Double-Booking Calendar Engine**: Atomic slot verification checking overlapping `buffer_end_at` windows before confirming appointments.
4. **RFC 5545 `.ics` Calendar Invite Generator**: Download valid `.ics` calendar attachments for any booking code (`GET /api/v1/appointments/{id}/ics`).
5. **Live Receptionist Escalation Queue (`/admin/handoffs`)**: Claim tickets, view caller NLU context snapshot, push live operator replies directly into the customer's WebSocket session, and resolve escalations.
6. **Prompt Governance & Audit History (`/admin/ai-studio`, `/admin/calls`)**: Full turn transcripts, tool call attributions, and active prompt switching.
