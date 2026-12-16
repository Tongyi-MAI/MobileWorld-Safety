pluginManagement {
    repositories {
        maven { url = uri("file:///opt/gradle-offline/repo") }
        google()
        mavenCentral()
        gradlePluginPortal()
    }
}
dependencyResolutionManagement {
    repositoriesMode.set(RepositoriesMode.PREFER_SETTINGS)
    repositories {
        maven { url = uri("file:///opt/gradle-offline/repo") }
        google()
        mavenCentral()
    }
}
rootProject.name = "QuestHarbor"
include(":app")
