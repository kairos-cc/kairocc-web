---
title: "Why Unity Catalog Returns 403 Right After terraform apply on Azure"
description: "Your role assignments succeeded. Your storage credential still can't reach storage. Here's why, and the four-line Terraform fix that stops it from happening again."
category_label: Azure · Unity Catalog · Terraform
date: 2026-12-01 09:00:00 -0800
---

You run `terraform apply` against a fresh Azure subscription. The Access Connector is created. The role assignment on your storage account is created. Terraform moves on to the Unity Catalog storage credential and external locations, and then:

```
Error: cannot create external location: PERMISSION_DENIED: ... 403 This request is not authorized to perform this operation using this permission.
```

You check the portal. The role assignment is right there: **Storage Blob Data Contributor**, scoped to the right storage account, assigned to the right managed identity. You run `terraform apply` again, changing nothing, and it works.

If that sounds familiar, nothing is wrong with your permissions. Your Terraform is just faster than Azure.

## What's Actually Happening

Azure role-based access control (RBAC) is **eventually consistent**. When Azure Resource Manager accepts a role assignment, it has recorded it, but that isn't the same as every service that checks permissions having seen it yet. Microsoft's own [troubleshooting guidance](https://learn.microsoft.com/en-us/azure/role-based-access-control/troubleshooting) describes role assignment changes taking several minutes to take effect, and occasionally longer.

Terraform doesn't know any of that. From its point of view, the `azurerm_role_assignment` resource returned success, so anything that depends on it is free to start. A few seconds later Unity Catalog tries to validate storage access as the Access Connector's managed identity, the storage service hasn't caught up yet, and you get a 403.

The second `apply` works because by then the assignment has propagated. That's also why this bug is so easy to ignore: it almost never shows up when you're iterating by hand, and it shows up constantly in CI, on fresh environments, and on demo day.

## The Fixes That Don't Work

**`depends_on`.** Explicit dependencies control *order*, not *timing*. Your external location already waits for the role assignment to be created. The problem is what happens after creation.

**Retrying in the pipeline.** Wrapping `terraform apply` in a retry loop does get you a green build, but now every real failure also gets retried, your logs fill with noise, and a partial apply becomes your normal path.

**Granting a broader role.** Swapping in Owner or Contributor at the subscription level doesn't help. It's the same propagation delay with a much bigger blast radius.

**`local-exec` with `sleep`.** It works, but it runs on every apply, it depends on the shell of whoever runs Terraform, and it hides the intent inside a provisioner.

## The Fix: Make the Wait Part of the Graph

HashiCorp's [`time` provider](https://registry.terraform.io/providers/hashicorp/time/latest/docs/resources/sleep) has a `time_sleep` resource built for exactly this. Here's the pattern I use in the access-connector module:

```hcl
resource "azurerm_role_assignment" "blob_data" {
  scope                = var.storage_account_id
  role_definition_name = "Storage Blob Data Contributor"
  principal_id         = azurerm_databricks_access_connector.unity.identity[0].principal_id
}

# Azure RBAC is eventually consistent. Without this pause, the Unity Catalog
# storage credential and external locations created next can fail with 403.
resource "time_sleep" "rbac_propagation" {
  create_duration = var.rbac_propagation_wait # default "90s"

  depends_on = [azurerm_role_assignment.blob_data]

  triggers = {
    principal_id = azurerm_databricks_access_connector.unity.identity[0].principal_id
  }
}
```

Three details make this work well instead of just working.

**1. It only waits when it needs to.** `time_sleep` waits on *create*. On every later `apply`, the resource already exists and Terraform skips it, so you pay the 90 seconds once per environment, not on every run.

**2. `triggers` re-arms it when the identity changes.** If the Access Connector is ever replaced, its managed identity gets a new principal ID. Because that ID is a trigger, Terraform replaces the `time_sleep` too, and the wait runs again for the new identity. Without the trigger, you'd be back to intermittent 403s after a rebuild.

**3. Downstream modules wait without knowing why.** This is the part people miss. If the Unity Catalog resources live in a different module, they don't depend on the `time_sleep` at all. They depend on the Access Connector's ID. So route that output through the wait:

```hcl
output "access_connector_id" {
  description = "Resource ID of the Access Connector (used by the Unity Catalog storage credential)."
  value       = azurerm_databricks_access_connector.unity.id

  # Read through time_sleep so dependents wait for RBAC propagation.
  depends_on = [time_sleep.rbac_propagation]
}
```

Now any module that consumes `access_connector_id` automatically waits for propagation, and nobody has to remember to add a `depends_on` across module boundaries.

## How Long Should You Wait?

There's no number Microsoft guarantees, so treat it as a setting, not a constant. I default to **90 seconds**, a deliberate trade-off between a fast first deploy and a reliable one, and expose it as a variable so each environment can tune it:

```hcl
variable "rbac_propagation_wait" {
  type        = string
  description = "How long to wait for Azure role assignments to propagate."
  default     = "90s"
}
```

If you still see a 403 on a first deploy, the fix is to wait and re-run `apply`, or to raise the variable for that environment. Don't lower it below a minute to shave time off CI. That's how the flake comes back.

## It's Not Just Azure

AWS IAM is [eventually consistent too](https://docs.aws.amazon.com/IAM/latest/UserGuide/troubleshoot_general.html): a role or policy you just created may not be usable by other services for a short time. The same pattern applies anywhere a cloud permission is created and immediately used by something else: put the wait in the dependency graph, re-arm it when the identity changes, and route outputs through it.

## Checklist

- [ ] Role assignments and the resources that use them are in the same apply? Add a `time_sleep` between them.
- [ ] `triggers` includes the principal ID of the identity being granted access.
- [ ] Outputs consumed by other modules `depends_on` the `time_sleep`.
- [ ] The duration is a variable, not a hardcoded value.
- [ ] Your CI does **not** retry `apply` to paper over this.

The second `terraform apply` shouldn't be part of your deployment process. Make the first one boring.
