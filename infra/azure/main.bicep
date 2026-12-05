targetScope = 'subscription'

@description('Resource group to declare in the selected subscription.')
param resourceGroupName string = 'itstudio-oie'

@description('Azure region for the group and all application resources.')
@allowed([
  'westeurope'
])
param location string = 'westeurope'

@description('Publicly pullable Linux image for apps/api, pinned as registry/repository@sha256:digest. No default image is deployed.')
@minLength(1)
param containerImage string

@description('Container App name, unique within the resource group.')
param appName string = 'itstudio-oie-api'

resource group 'Microsoft.Resources/resourceGroups@2024-03-01' = {
  name: resourceGroupName
  location: location
}

module application './application.bicep' = {
  name: 'oie-container-app'
  scope: group
  params: {
    location: location
    appName: appName
    containerImage: containerImage
  }
}

output resourceGroupId string = group.id
output endpoint string = application.outputs.endpoint
