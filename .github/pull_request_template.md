## Description

[Provide a clear and concise description of the changes made in this pull request.]

## Related Issue(s)

[Link or reference any relevant issues or tasks addressed by this PR, e.g., #123.]

## Endpoints Affected

- [ ] `GET /v1/sensors` (current sensor state)
- [ ] `GET /v1/sensors/stream` (live SSE feed)
- [ ] `GET /v1/sensors/{id}` / `/{id}/history`
- [ ] `GET /v1/zones` (zone summaries)
- [ ] `GET /v1/zones/{id}/history` (Gold mart historical data)
- [ ] Infrastructure (Terraform)
- [ ] CI/CD (GitHub Actions)

## How Has This Been Tested?

[Describe the testing performed. Include any Redis inspection output or S3 data screenshots if applicable.]

## Checklist

- [ ] My code follows the project's style guidelines.
- [ ] I have updated the documentation (if applicable).
- [ ] Changes have been thoroughly tested.
- [ ] New and existing unit tests pass locally with my changes.
- [ ] Terraform changes have been reviewed with `terraform plan` output attached.
- [ ] No sensitive data or credentials are included in this PR.
