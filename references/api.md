# Portal API reference

Base URL: `https://boss.emulab.net:43794`. Auth header: `X-Api-Token`.
Optional headers: `X-Api-Elaborate: true` (full child objects),
`X-Api-Force-Update: true` (force update/delete).

Every path needs a trailing slash; the Portal 307-redirects bare paths.

## Experiments

### `GET /experiments`

Query: `experiment_id`, `creator`, `project`

### `POST /experiments`

Body `ExperimentCreate` — required: name, project, profile_name, profile_project:

- `name`: string
- `project`: string
- `group`: string
- `profile_name`: string
- `profile_project`: string
- `start_at`: string
- `stop_at`: string
- `duration`: integer
- `paramset_name`: string
- `paramset_owner`: string
- `bindings`: AnyObject
- `refspec`: string
- `sshpubkey`: string

### `GET /experiments/{experiment_id}`

### `PUT /experiments/{experiment_id}`

Body `ExtensionRequest`:

- `expires_at`: string
- `extend_by`: integer
- `reason`: string

### `PATCH /experiments/{experiment_id}`

Body `ExperimentModify` — required: bindings:

- `bindings`: AnyObject

### `DELETE /experiments/{experiment_id}`

### `GET /experiments/{experiment_id}/manifests`

### `GET /experiments/{experiment_id}/node/{client_id}`

### `POST /experiments/{experiment_id}/node/{client_id}/powercycle`

### `POST /experiments/{experiment_id}/node/{client_id}/reboot`

### `POST /experiments/{experiment_id}/node/{client_id}/reload`

### `POST /experiments/{experiment_id}/node/{client_id}/start`

### `POST /experiments/{experiment_id}/node/{client_id}/stop`

### `POST /experiments/{experiment_id}/nodes/powercycle`

### `POST /experiments/{experiment_id}/nodes/reboot`

### `POST /experiments/{experiment_id}/nodes/reload`

### `POST /experiments/{experiment_id}/nodes/start`

### `POST /experiments/{experiment_id}/nodes/stop`

### `POST /experiments/{experiment_id}/snapshot/{client_id}`

Body `SnapshotRequest` — required: image_name:

- `image_name`: string
- `whole_disk`: boolean

### `GET /experiments/{experiment_id}/snapshot/{snapshot_id}`

### `POST /experiments/{experiment_id}/vlan/{source_lan}/connect`

Query: `target_id`, `target_lan`

### `POST /experiments/{experiment_id}/vlan/{source_lan}/disconnect`

## Profiles

### `GET /profiles`

Query: `profile_id`, `creator`, `project`, `profile_name`

### `POST /profiles`

Body `ProfileCreate` — required: name, project:

- `name`: string
- `project`: string
- `public`: boolean
- `project_writable`: boolean
- `repository_url`: string
- `script`: string

### `GET /profiles/{profile_id}`

### `PATCH /profiles/{profile_id}`

Body `ProfileModify`:

- `script`: string
- `public`: boolean
- `project_writable`: boolean

### `PUT /profiles/{profile_id}`

### `DELETE /profiles/{profile_id}`

### `GET /profiles/{profile_id}/versions/{version_id}`

### `DELETE /profiles/{profile_id}/versions/{version_id}`

## Reservation groups

### `GET /resgroups`

Query: `resgroup_id`, `creator`, `project`

### `POST /resgroups`

Query: `duration`, `noautoapprove`

Body `ResGroup` — required: project, reason:

- `id`: string
- `reason`: string
- `project`: string
- `group`: string
- `creator`: string
- `created_at`: string
- `start_at`: string
- `expires_at`: string
- `powder_zones`: PowderZones
- `nodetypes`: ResGroupNodeTypes
- `ranges`: ResGroupRanges
- `routes`: ResGroupRoutes

### `POST /resgroups/search`

Query: `duration`

Body `ResGroupSearch` — required: project:

- `project`: string
- `group`: string
- `nodetypes`: ResGroupNodeTypes
- `ranges`: ResGroupRanges
- `routes`: ResGroupRoutes

### `GET /resgroups/{resgroup_id}`

### `PUT /resgroups/{resgroup_id}`

Query: `duration`, `noautoapprove`

Body `ResGroup` — required: project, reason:

- `id`: string
- `reason`: string
- `project`: string
- `group`: string
- `creator`: string
- `created_at`: string
- `start_at`: string
- `expires_at`: string
- `powder_zones`: PowderZones
- `nodetypes`: ResGroupNodeTypes
- `ranges`: ResGroupRanges
- `routes`: ResGroupRoutes

### `DELETE /resgroups/{resgroup_id}`

### `POST /resgroups/{resgroup_id}/reservations`

Query: `noautoapprove`

Body `ResGroupReservation`:

- `nodetype`: ResGroupNodeType
- `range`: ResGroupRange
- `route`: ResGroupRoute

### `DELETE /resgroups/{resgroup_id}/reservations/{reservation_id}`

## Tokens

### `POST /tokens/redeem`

Body `Auth0TokenRequest` — required: code:

- `grant_type`: string
- `code`: string
- `client_id`: string
- `client_secret`: string
- `redirect_uri`: string

### `GET /tokens/this`

### `PUT /tokens/this/refresh`

## Version

### `GET /version`

## Schemas

### `ExperimentCreate` — required: name, project, profile_name, profile_project

- `name`: string — A human readable name for the experiment
- `project`: string — The project the experiment is instantiated in.
- `group`: string — The project subgroup the experiment is instantiated in.
- `profile_name`: string — The name of the profile.
- `profile_project`: string — The name of the profile project
- `start_at`: string — Schedule experiment to start at a future time
- `stop_at`: string — Schedule experiment to stop at a future time
- `duration`: integer — Initial experiment duration in hours
- `paramset_name`: string — Optional name of a parameter set to apply to the profile
- `paramset_owner`: string — The owner of the parameter set
- `bindings`: AnyObject — Optional bindings to apply to the profile as a JSON object
- `refspec`: string — For a repository based profile, optionally specify a refspec[:hash] to use instead of the HEAD of the default branch
- `sshpubkey`: string — Additional ssh public key for the experiment.

### `ExtensionRequest`

- `expires_at`: string — Set the experiment expiration to GMT Date/Time
- `extend_by`: integer — Number of hours to add to the current experiment expiration
- `reason`: string — Pithy description of why you need these resources for longer

### `ExperimentModify` — required: bindings

- `bindings`: AnyObject — Bindings to apply to the profile as a JSON string

### `SnapshotRequest` — required: image_name

- `image_name`: string — The name of the image to create or update
- `whole_disk`: boolean — Take a whole disk image.

### `ProfileCreate` — required: name, project

- `name`: string — Profile name
- `project`: string — The project of the profile
- `public`: boolean — The profile can be instantiated by any user
- `project_writable`: boolean — The profile can be modified by other members of its project
- `repository_url`: string — Optional URL of the repository (for repo backed profiles)
- `script`: string — The GENI lib python script (when not repo backed)

### `ProfileModify`

- `script`: string — The GENI lib python script (when not repo backed)
- `public`: boolean — The profile can be instantiated by any user
- `project_writable`: boolean — The profile can modified by other members of its project

### `ResGroup` — required: project, reason

- `id`: string — Unique identifier of the reservation group
- `reason`: string — Pithy description of why you want to reserve these resources
- `project`: string — The project of the reservation group
- `group`: string — The project subgroup of the reservation group
- `creator`: string — The name of the creator.
- `created_at`: string — Creation time.
- `start_at`: string — Resgroup start time. When creating a resgroup this can be left unset, which means the resgroup should start immediately. When modifying a resgroup, the start time can be changed until the resgroup is approved. 
- `expires_at`: string — Resgroup expiration time. When supplied (instead of a duration), this must be later then start_at. When modifying a resgroup, the expiration can be changed until the resgroup is approved. Once the resgroup is approved, the expiration can be moved earlier, but not later.
- `powder_zones`: PowderZones
- `nodetypes`: ResGroupNodeTypes
- `ranges`: ResGroupRanges
- `routes`: ResGroupRoutes

### `ResGroupSearch` — required: project

- `project`: string — The project of the reservation group
- `group`: string — The project subgroup of the reservation group
- `nodetypes`: ResGroupNodeTypes
- `ranges`: ResGroupRanges
- `routes`: ResGroupRoutes

### `SnapshotStatus`

- `id`: string — Unique identifier of the snapshot request
- `status`: string — Current status of the snapshot
- `status_timestamp`: string — Timestamp of last status update
- `image_size`: integer — Current size of the image in KB
- `image_urn`: string — URN of the new image
- `error_message`: string — Error message when snapshot_status indicates failure

