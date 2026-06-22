from django import forms


class AssetFilterForm(forms.Form):
    type_name = forms.CharField(
        label="Asset type",
        required=False,
        initial="Table",
        widget=forms.TextInput(attrs={"placeholder": "Table"}),
    )
    name = forms.CharField(label="Name contains", required=False)
    domain_id = forms.CharField(label="Domain ID", required=False)
    community_id = forms.CharField(label="Community ID", required=False)
    limit = forms.IntegerField(
        label="Limit", required=False, initial=50, min_value=1, max_value=1000
    )


class ContractUploadForm(forms.Form):
    file = forms.FileField(
        label="Data Contract (JSON)",
        help_text="Upload the Data Contract JSON file.",
    )
    dry_run = forms.BooleanField(
        label="Dry run (simulate, no writes)", required=False, initial=True
    )
