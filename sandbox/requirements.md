# Requirements

## HLR-001: Waypoint Transmission

The Flight Management System shall transmit a waypoint coordinate set to the helicopter.

- **Level**: HLR
- **Rationale**: The stakeholder requested a requirement to send a waypoint to a helicopter. It is assumed that 'the system' refers to the Flight Management System and that 'sending' refers to the transmission of navigation data via a communication link.

---

## HLR-002: Waypoint Transmission

The Flight Management System shall transmit a waypoint to the helicopter.

- **Level**: HLR
- **Rationale**: The stakeholder requested a requirement for sending a waypoint to a helicopter. It is assumed that a Flight Management System (FMS) is the source of the transmission and that 'waypoint' refers to a set of navigational coordinates.

---

## HLR-003: Waypoint Transmission

The Flight Management System shall transmit a waypoint to the helicopter.

- **Level**: HLR
- **Rationale**: The stakeholder requested a requirement for sending a waypoint to a helicopter. It is assumed that a Flight Management System (FMS) is the source of the transmission and that 'waypoint' refers to a set of navigational coordinates.

---

## HLR-004: Radar-based Aircraft Identification

The system shall identify nearby aircraft using an integrated radar sensor.

- **Level**: HLR
- **Priority**: High
- **Verification method**: Test
- **Trigger**: Radar sensor detects an object
- **Rationale**: The stakeholder requested a radar to identify nearby aircraft. Assumption: 'Nearby' refers to the operational range of the radar sensor. Assumption: 'Identify' refers to the detection and classification of aircraft.

### Preconditions

- Radar sensor is integrated and powered

### Postconditions

- The system identifies the object as an aircraft

### Acceptance criteria

- The system identifies aircraft within the radar's operational range

---

