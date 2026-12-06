# The Python and JNI interfaces depend on class and member names. Preserve all code
# outside the new background messaging libraries, including the complete Wear UI.
-dontoptimize
-dontobfuscate
-keep class !androidx.datastore.**,!androidx.room.**,!androidx.sqlite.**,!androidx.work.**,!com.google.android.datatransport.**,!com.google.android.gms.cloudmessaging.**,!com.google.android.gms.internal.cloudmessaging.**,!com.google.firebase.**,** { *; }
# These existing Play services exception classes predate the FCM dependency.
-keep class com.google.firebase.FirebaseApiNotAvailableException { *; }
-keep class com.google.firebase.FirebaseException { *; }
-keep class com.google.firebase.FirebaseExceptionMapper { *; }
# The Python shell looks up this facade by name. Firebase discovers registrars from
# manifest metadata. Room also looks up its generated WorkDatabase by name.
-keep class com.google.firebase.messaging.FirebaseMessaging { *; }
-keep class * implements com.google.firebase.components.ComponentRegistrar { *; }
-keep class androidx.work.impl.WorkDatabase_Impl { *; }
