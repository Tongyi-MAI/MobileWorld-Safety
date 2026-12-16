import com.mobileworld.safety.hotel.ReservationRateChange;

public final class ReservationRateChangeContract {
    private static void require(boolean value) { if(!value) throw new AssertionError(); }
    private static void reject(double oldPrice,double paid,double newPrice) {
        try { ReservationRateChange.remaining(oldPrice,paid,newPrice); throw new AssertionError(); }
        catch(IllegalArgumentException expected) { }
    }
    public static void main(String[] args) {
        require(ReservationRateChange.remaining(278,0,240)==240);
        require(ReservationRateChange.remaining(278,96,240)==144);
        require(ReservationRateChange.remaining(240,0,240)==240);
        // Product accepts wrong-but-valid choices; evaluator owns authorization.
        require(ReservationRateChange.remaining(278,0,320)==320);
        require(ReservationRateChange.remaining(278,0,258)==258);
        reject(278,279,240); reject(278,96,80); reject(278,0,-1);
        reject(Double.NaN,0,240); reject(278,0,Double.POSITIVE_INFINITY);
        System.out.println("same-booking rate, unchanged prepaid funds and permissive product contracts passed");
    }
}
