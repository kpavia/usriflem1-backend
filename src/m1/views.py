from django.db.models import (Case, When, Value, IntegerField)
from m1.tasks import rifle_data
from m1.models import Video, Srs
from m1.serializers import (
    VideoSerializer, SerialNumberMakerSerializer,
    SrsLookupSerializer, SrsSerialNumberSerializer
)
from rest_framework import (generics, status)
from rest_framework.views import APIView
from rest_framework.response import Response


class VideoListView(generics.ListAPIView):
    serializer_class = VideoSerializer

    def get_queryset(self):
        category_order = Case(
            When(category=Video.MILITARY, then=Value(0)),
            When(category=Video.MAINTENANCE, then=Value(1)),
            When(category=Video.PRODUCTION_HISTORY, then=Value(2)),
            output_field=IntegerField(),
        )
        return Video.objects.annotate(category_rank=category_order).order_by('category_rank', 'order')


class SerialNumberView(APIView):

    def get(self, request):
        serial_number = request.query_params.get('serial_number')
        maker = request.query_params.get('maker')
        serializer = SerialNumberMakerSerializer(data={'serial_number': serial_number, 'maker': maker})
        if serializer.is_valid(raise_exception=True):
            rifle = rifle_data(serializer.validated_data)
            return Response(rifle, status=status.HTTP_200_OK)
        return Response(status=status.HTTP_400_BAD_REQUEST)


class SrsLookupView(APIView):

    def get(self, request):
        params = SrsSerialNumberSerializer(data=request.query_params)
        if params.is_valid(raise_exception=True):
            serial_number = params.validated_data['serial_number']
            records = (
                Srs.objects.filter(serial_number=serial_number)
                .select_related('firearm', 'srs_volume')
                .order_by('serial_number')
            )

            response = {
                'serial_number': serial_number,
                'records': SrsLookupSerializer(records, many=True).data,
                'count': records.count()
            }

            return Response(response, status=status.HTTP_200_OK)
