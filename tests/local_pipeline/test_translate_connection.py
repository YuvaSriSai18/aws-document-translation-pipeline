import boto3

print("Creating Amazon Translate client...")

client = boto3.client(
    "translate",
    region_name="us-east-1"
)

print("Client created successfully!")

try:
    response = client.translate_text(
        Text="Technology makes our lives easier.",
        SourceLanguageCode="en",
        TargetLanguageCode="te"
    )

    print("\nTranslation successful!")
    print("Telugu:", response["TranslatedText"])

except Exception as error:
    print("\nTranslation failed:")
    print(type(error).__name__, error)